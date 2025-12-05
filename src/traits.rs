use std::marker::PhantomData;

use pyo3::prelude::*;
use pyo3::types::PyList;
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
    type Item = A;
    fn next(&mut self) -> Option<A> {
        match self.iterator.call_method0("__next__") {
            // TODO no unwrap
            Ok(x) => Some(A::unchecked_from_bound(x)),
            Err(e) if e.is_instance_of::<PyStopIteration>(self.iterator.py()) => None,
            // TODO no panic
            Err(e) => panic!("{e}"),
        }
    }
}

pub trait HasBpyPropCollectionTargets {
    type GetTarget: BpyPropCollectionTarget;
    type SetTarget: BpyPropCollectionTarget;
}

pub trait BpyPropCollectionTarget {
    fn attribute_name(&self) -> String;
    fn to_pylist<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>>;
    fn set_from_pylist<'py>(&mut self, py: Bound<'py, PyList>) -> PyResult<()>;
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
        let attr = target.attribute_name();
        let arr = target.to_pylist(self.bound().py())?;
        self.bound().call_method1("foreach_set", (&attr, &arr)).map_err(|e| {
            PyRuntimeError::new_err(format!("BpyPropCollection::foreach_set {attr}: {e}"))
        })?;
        Ok(())
    }

    fn foreach_get(&self, target: &mut <Self::Item as HasBpyPropCollectionTargets>::GetTarget) -> PyResult<()> {
        let attr = target.attribute_name();
        let arr = target.to_pylist(self.bound().py())?;
        self.bound().call_method1("foreach_get", (&attr, &arr)).map_err(|e| {
            PyRuntimeError::new_err(format!("BpyPropCollection::foreach_get {attr}: {e}"))
        })?;
        target.set_from_pylist(arr)?;
        Ok(())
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
