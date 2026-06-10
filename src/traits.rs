use std::marker::PhantomData;

use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList};
use pyo3::exceptions::{PyIndexError, PyRuntimeError, PyStopIteration};

use crate::NodeSocket;

pub type DummyNullItems = String;
pub type DummyDefaultItems = String;

pub trait IntoItems<A> {
    const INTO_ITEMS: A;
}

pub trait BpyStruct<'py>: IntoPyObject<'py>
{
    const PYTHON_TYPE: &'static str;
    fn bound(&self) -> &Bound<'py, PyAny>;
    fn unchecked_from_bound(raw: Bound<'py, PyAny>) -> Self;

    fn set_prop<V: IntoPyObject<'py>>(&self, key: &str, value: V) -> PyResult<()> {
        self.bound().set_item(key, value)
    }

    fn as_pointer(&self) -> PyResult<usize> {
        self.bound().call_method0("as_pointer")?.extract()
    }
}

pub struct BpyPropCollectionIterator<'py, A> {
    phantom: PhantomData<A>,
    iterator: Bound<'py, PyAny>,
}

impl<'py, A: BpyStruct<'py>> Iterator for BpyPropCollectionIterator<'py, A> {
    type Item = PyResult<A>;
    fn next(&mut self) -> Option<PyResult<A>> {
        match self.iterator.call_method0("__next__") {
            Ok(x) => Some(Ok(A::unchecked_from_bound(x))),
            Err(e) if e.is_instance_of::<PyStopIteration>(self.iterator.py()) => None,
            Err(e) => Some(Err(e)),
        }
    }
}

pub trait HasBpyPropCollectionTargets {
    type GetTarget: BpyPropCollectionTarget;
    type SetTarget: BpyPropCollectionTarget;
}

/// Flattened borrowed view of a foreach target's storage.
pub enum TargetValues<'a> {
    F32(&'a [f32]),
    I64(&'a [i64]),
    Bool(&'a [bool]),
}

/// Flattened owned values to store back into a foreach target.
pub enum OwnedTargetValues {
    F32(Vec<f32>),
    I64(Vec<i64>),
    Bool(Vec<bool>),
}

pub trait BpyPropCollectionTarget {
    fn attribute_name(&self) -> String;
    fn values(&self) -> TargetValues<'_>;
    fn set_values(&mut self, values: OwnedTargetValues) -> PyResult<()>;
}

/// Build an array.array matching blender's raw types for the fast
/// (buffer protocol) foreach path: f32 -> 'f', i32 -> 'i', bool -> 'B'.
fn foreach_buffer<'py>(py: Python<'py>, values: &TargetValues<'_>) -> PyResult<Bound<'py, PyAny>> {
    let array_type = py.import("array")?.getattr("array")?;
    match values {
        TargetValues::F32(v) => {
            array_type.call1(("f", PyBytes::new(py, bytemuck::cast_slice(v))))
        }
        TargetValues::I64(v) => {
            let raw: Vec<i32> = v.iter().map(|&x| x as i32).collect();
            array_type.call1(("i", PyBytes::new(py, bytemuck::cast_slice(&raw))))
        }
        TargetValues::Bool(v) => {
            let raw: Vec<u8> = v.iter().map(|&b| b as u8).collect();
            array_type.call1(("B", PyBytes::new(py, &raw)))
        }
    }
}

fn foreach_read_buffer(
    buf: &Bound<'_, PyAny>,
    kind: &TargetValues<'_>,
) -> PyResult<OwnedTargetValues> {
    let bytes: Vec<u8> = buf.call_method0("tobytes")?.extract()?;
    Ok(match kind {
        TargetValues::F32(_) => OwnedTargetValues::F32(bytemuck::pod_collect_to_vec(&bytes)),
        TargetValues::I64(_) => OwnedTargetValues::I64(
            bytemuck::pod_collect_to_vec::<u8, i32>(&bytes)
                .into_iter()
                .map(|x| x as i64)
                .collect(),
        ),
        TargetValues::Bool(_) => {
            OwnedTargetValues::Bool(bytes.into_iter().map(|b| b != 0).collect())
        }
    })
}

/// Boxed fallback for props whose raw type is not f32/i32/bool (blender
/// rejects buffers of mismatched item size).
fn foreach_list<'py>(py: Python<'py>, values: &TargetValues<'_>) -> PyResult<Bound<'py, PyList>> {
    match values {
        TargetValues::F32(v) => PyList::new(py, *v),
        TargetValues::I64(v) => PyList::new(py, *v),
        TargetValues::Bool(v) => PyList::new(py, *v),
    }
}

fn foreach_read_list(
    list: &Bound<'_, PyList>,
    kind: &TargetValues<'_>,
) -> PyResult<OwnedTargetValues> {
    Ok(match kind {
        TargetValues::F32(_) => OwnedTargetValues::F32(list.extract()?),
        TargetValues::I64(_) => OwnedTargetValues::I64(list.extract()?),
        TargetValues::Bool(_) => OwnedTargetValues::Bool(list.extract()?),
    })
}

pub trait IsBpyPropCollection<'py>: BpyStruct<'py> {
    type Item: HasBpyPropCollectionTargets + BpyStruct<'py>;

    fn get(&self, key: &str) -> PyResult<Option<Self::Item>> {
        match self.bound().call_method1("get", (key,))?.extract()? {
            None => Ok(None),
            Some(i) => Ok(Some(Self::Item::unchecked_from_bound(i))),
        }
    }

    fn get_index(&self, index: usize) -> PyResult<Option<Self::Item>> {
        match self.bound().call_method1("__getitem__", (index,)) {
            Ok(a) => Ok(Some(Self::Item::unchecked_from_bound(a.extract()?))),
            Err(e) if e.is_instance_of::<PyIndexError>(self.bound().py()) => Ok(None),
            Err(e) => Err(e),
        }
    }

    fn len(&self) -> PyResult<usize> {
        let builtins = PyModule::import(self.bound().py(), "builtins")?;
        builtins.call_method1("len", (self.bound(),))?.extract()
    }

    fn iter(&self) -> PyResult<BpyPropCollectionIterator<'py, Self::Item>> {
        let iterator = self.bound().call_method0("__iter__")?;
        Ok(BpyPropCollectionIterator { phantom: PhantomData, iterator })
    }

    fn foreach_set(&mut self, target: <Self::Item as HasBpyPropCollectionTargets>::SetTarget) -> PyResult<()> {
        let py = self.bound().py();
        let attr = target.attribute_name();
        let values = target.values();
        // Fast path: buffer protocol, falling back to a boxed list for
        // props whose raw type doesn't match the buffer's.
        let buf = foreach_buffer(py, &values)?;
        if self.bound().call_method1("foreach_set", (&attr, &buf)).is_ok() {
            return Ok(());
        }
        let list = foreach_list(py, &values)?;
        self.bound().call_method1("foreach_set", (&attr, &list)).map_err(|e| {
            PyRuntimeError::new_err(format!("BpyPropCollection::foreach_set {attr}: {e}"))
        })?;
        Ok(())
    }

    fn foreach_get(&self, target: &mut <Self::Item as HasBpyPropCollectionTargets>::GetTarget) -> PyResult<()> {
        let py = self.bound().py();
        let attr = target.attribute_name();
        // Fast path: buffer protocol, falling back to a boxed list for
        // props whose raw type doesn't match the buffer's.
        let buf = foreach_buffer(py, &target.values())?;
        let values = match self.bound().call_method1("foreach_get", (&attr, &buf)) {
            Ok(_) => foreach_read_buffer(&buf, &target.values())?,
            Err(_) => {
                let list = foreach_list(py, &target.values())?;
                self.bound().call_method1("foreach_get", (&attr, &list)).map_err(|e| {
                    PyRuntimeError::new_err(format!("BpyPropCollection::foreach_get {attr}: {e}"))
                })?;
                foreach_read_list(&list, &target.values())?
            }
        };
        target.set_values(values)
    }
}

pub struct BpyPropCollection<'py, A>(PhantomData<A>, Bound<'py, PyAny>);

impl<'py, A> FromPyObject<'_, 'py> for BpyPropCollection<'py, A> {
    type Error = PyErr;
    fn extract(ob: Borrowed<'_, 'py, PyAny>) -> Result<Self, Self::Error> {
        Ok(Self(PhantomData, FromPyObject::extract(ob)?))
    }
}

impl<'py, A> IntoPyObject<'py> for BpyPropCollection<'py, A> {
    type Target = PyAny;
    type Output = Bound<'py, Self::Target>;
    type Error = PyErr;
    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {
        Ok(self.1)
    }
}

impl<'a, 'py, A> IntoPyObject<'py> for &'a BpyPropCollection<'py, A> {
    type Target = PyAny;
    type Output = Borrowed<'a, 'py, Self::Target>;
    type Error = PyErr;
    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {
        Ok(self.1.as_borrowed())
    }
}

impl<'py, A> BpyStruct<'py> for BpyPropCollection<'py, A> {
    const PYTHON_TYPE: &'static str = "bpy_prop_collection";
    fn bound(&self) -> &Bound<'py, PyAny> {
        &self.1
    }
    fn unchecked_from_bound(bound: Bound<'py, PyAny>) -> Self {
        Self(PhantomData, bound)
    }
}

pub trait IndexedNodeSocket<'py> {
    type SocketType: BpyStruct<'py>;
    fn socket_index(self) -> usize;
}

pub trait HasInputSocket<'py, S>
where
    Self: BpyStruct<'py>,
    S: IndexedNodeSocket<'py>,
{
    fn get_input(&self, socket: S) -> PyResult<S::SocketType> {
        let inputs = self.bound().getattr("inputs")?;
        let socket = inputs.get_item(socket.socket_index())?;
        Ok(S::SocketType::unchecked_from_bound(socket))
    }
}

pub trait HasOutputSocket<'py, S>
where
    Self: BpyStruct<'py>,
    S: IndexedNodeSocket<'py>,
{
    fn get_output(&self, socket: S) -> PyResult<S::SocketType> {
        let outputs = self.bound().getattr("outputs")?;
        let socket = outputs.get_item(socket.socket_index())?;
        Ok(S::SocketType::unchecked_from_bound(socket))
    }
}

pub struct SocketIndex(pub usize);

impl<'py> IndexedNodeSocket<'py> for SocketIndex {
    type SocketType = NodeSocket<'py>;
    fn socket_index(self) -> usize {
        self.0
    }
}

impl<'py, A: BpyStruct<'py>> HasOutputSocket<'py, SocketIndex> for A {}
impl<'py, A: BpyStruct<'py>> HasInputSocket<'py, SocketIndex> for A {}
