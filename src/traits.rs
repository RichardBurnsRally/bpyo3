use std::marker::PhantomData;

use pyo3::intern;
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

    /// Python item assignment (`obj[key] = value`). On bpy structs this
    /// writes custom/ID properties and geometry-nodes modifier socket
    /// values — NOT regular RNA properties (use the generated setters).
    fn set_item<V: IntoPyObject<'py>>(&self, key: &str, value: V) -> PyResult<()> {
        self.bound().set_item(key, value)
    }

    /// Python item access (`obj[key]`). Counterpart to `set_item`; reads
    /// custom/ID properties and geometry-nodes modifier socket values.
    fn get_item(&self, key: &str) -> PyResult<Bound<'py, PyAny>> {
        self.bound().get_item(key)
    }

    fn as_pointer(&self) -> PyResult<usize> {
        self.bound().call_method0(intern!(self.bound().py(), "as_pointer"))?.extract()
    }
}

/// Expands to the wrapper struct, its GIL-independent `*Py` companion, and
/// the conversion impls shared by every generated bpy type. Names from the
/// expansion site (pyo3 prelude + crate::traits) are assumed in scope.
#[macro_export]
macro_rules! bpy_struct {
    ($(#[$meta:meta])* $name:ident, $name_py:ident, $python_type:literal) => {
        $(#[$meta])*
        #[derive(Clone, Debug)]
        pub struct $name<'py>(pub Bound<'py, PyAny>);
        #[derive(Debug)]
        pub struct $name_py(pub Py<PyAny>);
        impl Clone for $name_py {
            fn clone(&self) -> Self {
                Python::attach(|py| Self(self.0.clone_ref(py)))
            }
        }
        impl $name_py {
            pub fn bind<'py>(&self, py: Python<'py>) -> $name<'py> {
                $name(self.0.bind(py).clone())
            }
        }
        impl<'py> BpyStruct<'py> for $name<'py> {
            const PYTHON_TYPE: &'static str = $python_type;
            fn unchecked_from_bound(raw: Bound<'py, PyAny>) -> Self {
                // In debug builds, catch wrong wrapping early; types missing
                // from bpy.types (or import failures) skip the check.
                #[cfg(debug_assertions)]
                {
                    let is_instance = raw
                        .py()
                        .import("bpy")
                        .and_then(|m| m.getattr("types"))
                        .and_then(|t| t.getattr($python_type))
                        .and_then(|cls| raw.is_instance(&cls));
                    if let Ok(false) = is_instance {
                        panic!(
                            "unchecked_from_bound: expected {} but got python type '{}'",
                            $python_type,
                            raw.get_type()
                        );
                    }
                }
                Self(raw)
            }
            fn bound(&self) -> &Bound<'py, PyAny> {
                &self.0
            }
        }
        impl<'py> FromPyObject<'_, 'py> for $name<'py> {
            type Error = PyErr;
            fn extract(ob: Borrowed<'_, 'py, PyAny>) -> Result<Self, Self::Error> {
                Ok(Self(ob.to_owned()))
            }
        }
        impl<'a, 'py: 'a> IntoPyObject<'py> for &'a $name<'py> {
            type Target = PyAny;
            type Output = Borrowed<'a, 'py, Self::Target>;
            type Error = PyErr;
            fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {
                Ok(self.0.as_borrowed())
            }
        }
        impl<'py> IntoPyObject<'py> for $name<'py> {
            type Target = PyAny;
            type Output = Bound<'py, Self::Target>;
            type Error = PyErr;
            fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {
                Ok(self.0)
            }
        }
        impl<'py> $name<'py> {
            pub fn unbind(self) -> $name_py {
                $name_py(self.0.unbind())
            }
        }
    };
}

enum IterState<'py> {
    /// __iter__ not called yet; holds the collection.
    Pending(Bound<'py, PyAny>),
    /// Holds the python iterator.
    Active(Bound<'py, PyAny>),
    Done,
}

/// Lazy iterator over a bpy collection: `__iter__` runs on the first
/// `next()`, so obtaining the iterator is infallible and errors surface
/// as the first item.
pub struct BpyPropCollectionIterator<'py, A> {
    phantom: PhantomData<A>,
    state: IterState<'py>,
}

impl<'py, A> BpyPropCollectionIterator<'py, A> {
    fn new(collection: Bound<'py, PyAny>) -> Self {
        Self { phantom: PhantomData, state: IterState::Pending(collection) }
    }
}

impl<'py, A: BpyStruct<'py>> Iterator for BpyPropCollectionIterator<'py, A> {
    type Item = PyResult<A>;
    fn next(&mut self) -> Option<PyResult<A>> {
        loop {
            match std::mem::replace(&mut self.state, IterState::Done) {
                IterState::Done => return None,
                IterState::Pending(collection) => match collection.call_method0(intern!(collection.py(), "__iter__")) {
                    Ok(iterator) => self.state = IterState::Active(iterator),
                    Err(e) => return Some(Err(e)),
                },
                IterState::Active(iterator) => match iterator.call_method0(intern!(iterator.py(), "__next__")) {
                    Ok(x) => {
                        self.state = IterState::Active(iterator);
                        return Some(Ok(A::unchecked_from_bound(x)));
                    }
                    Err(e) if e.is_instance_of::<PyStopIteration>(iterator.py()) => return None,
                    Err(e) => {
                        self.state = IterState::Active(iterator);
                        return Some(Err(e));
                    }
                },
            }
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
    I32(&'a [i32]),
    /// UNSIGNED-subtype int props: same i32 storage, but blender's foreach
    /// buffer check requires the 'I' format for them.
    U32(&'a [i32]),
    Bool(&'a [bool]),
}

/// Flattened owned values to store back into a foreach target.
pub enum OwnedTargetValues {
    F32(Vec<f32>),
    I32(Vec<i32>),
    U32(Vec<i32>),
    Bool(Vec<bool>),
}

/// Mutable flattened view of a foreach target's storage, for writing
/// blender's foreach_get output directly into it.
pub enum TargetValuesMut<'a> {
    F32(&'a mut [f32]),
    I32(&'a mut [i32]),
    U32(&'a mut [i32]),
    /// Kinds that can't be written in place (bools: blender's bytes must be
    /// checked before becoming rust bool); foreach_get stages instead.
    Staged,
}

pub trait BpyPropCollectionTarget {
    fn attribute_name(&self) -> String;
    fn values(&self) -> TargetValues<'_>;
    fn values_mut(&mut self) -> TargetValuesMut<'_>;
    fn set_values(&mut self, values: OwnedTargetValues) -> PyResult<()>;
}

/// Exposes a region of rust memory to python via the buffer protocol, so
/// blender's foreach_get/foreach_set can memcpy directly into/out of our
/// Vecs (zero copies on the python side).
///
/// Safety: the pointer must stay valid while python can see the object.
/// Construct via `with_foreach_buffer`, which confines the object to one
/// foreach call and invalidates it afterwards.
#[pyclass(unsendable)]
pub struct ForeachBuffer {
    ptr: *mut u8,
    len_bytes: usize,
    itemsize: usize,
    // NUL-terminated struct-format string matching blender's raw type
    format: &'static [u8],
    readonly: bool,
    // item count, pointed to by Py_buffer::shape
    shape: [pyo3::ffi::Py_ssize_t; 1],
}

#[pymethods]
impl ForeachBuffer {
    unsafe fn __getbuffer__(
        slf: Bound<'_, Self>,
        view: *mut pyo3::ffi::Py_buffer,
        flags: std::os::raw::c_int,
    ) -> PyResult<()> {
        let me = slf.borrow();
        if me.ptr.is_null() {
            return Err(PyRuntimeError::new_err("ForeachBuffer used after invalidation"));
        }
        let readonly = if me.readonly { 1 } else { 0 };
        let ret = unsafe {
            pyo3::ffi::PyBuffer_FillInfo(
                view,
                slf.as_ptr(),
                me.ptr as *mut std::os::raw::c_void,
                me.len_bytes as pyo3::ffi::Py_ssize_t,
                readonly,
                flags,
            )
        };
        if ret != 0 {
            return Err(PyErr::fetch(slf.py()));
        }
        // FillInfo describes plain bytes; patch in the real item layout.
        unsafe {
            (*view).itemsize = me.itemsize as pyo3::ffi::Py_ssize_t;
            if !(*view).format.is_null() {
                (*view).format = me.format.as_ptr() as *mut std::os::raw::c_char;
            }
            if !(*view).shape.is_null() {
                (*view).shape = me.shape.as_ptr() as *mut pyo3::ffi::Py_ssize_t;
            }
        }
        Ok(())
    }

    unsafe fn __releasebuffer__(&self, _view: *mut pyo3::ffi::Py_buffer) {}
}

/// Run `f` with a buffer-protocol view (a memoryview re-exporting a
/// ForeachBuffer; blender accepts memoryviews but not arbitrary buffer
/// exporters) over the given memory, invalidating the exporter afterwards
/// in case python kept a reference.
///
/// Safety contract: `ptr` must point to `len_items * itemsize` valid bytes
/// for the duration of `f`, and must only be written through if
/// `readonly` is false.
pub fn with_foreach_buffer<'py, R>(
    py: Python<'py>,
    ptr: *mut u8,
    len_items: usize,
    itemsize: usize,
    format: &'static [u8],
    readonly: bool,
    f: impl FnOnce(&Bound<'py, PyAny>) -> R,
) -> PyResult<R> {
    let buf = Bound::new(py, ForeachBuffer {
        ptr,
        len_bytes: len_items * itemsize,
        itemsize,
        format,
        readonly,
        shape: [len_items as pyo3::ffi::Py_ssize_t],
    })?;
    let view = py.import("builtins")?.getattr("memoryview")?.call1((&buf,))?;
    let result = f(&view);
    // Release the memoryview's hold on our memory, then poison the
    // exporter so any retained reference fails loudly.
    view.call_method0("release")?;
    buf.borrow_mut().ptr = std::ptr::null_mut();
    Ok(result)
}

/// Boxed fallback for props whose raw type is not f32/i32/bool (blender
/// rejects buffers of mismatched item size).
fn foreach_list<'py>(py: Python<'py>, values: &TargetValues<'_>) -> PyResult<Bound<'py, PyList>> {
    match values {
        TargetValues::F32(v) => PyList::new(py, *v),
        TargetValues::I32(v) => PyList::new(py, *v),
        TargetValues::U32(v) => {
            let raw: Vec<u32> = v.iter().map(|&x| x as u32).collect();
            PyList::new(py, raw)
        }
        TargetValues::Bool(v) => PyList::new(py, *v),
    }
}

fn foreach_read_list(
    list: &Bound<'_, PyList>,
    kind: &TargetValues<'_>,
) -> PyResult<OwnedTargetValues> {
    Ok(match kind {
        TargetValues::F32(_) => OwnedTargetValues::F32(list.extract()?),
        TargetValues::I32(_) => OwnedTargetValues::I32(list.extract()?),
        TargetValues::U32(_) => OwnedTargetValues::U32(
            list.extract::<Vec<u32>>()?.into_iter().map(|x| x as i32).collect(),
        ),
        TargetValues::Bool(_) => OwnedTargetValues::Bool(list.extract()?),
    })
}

pub trait IsBpyPropCollection<'py>: BpyStruct<'py> {
    type Item: BpyStruct<'py>;

    fn get(&self, key: &str) -> PyResult<Option<Self::Item>> {
        match self.bound().call_method1(intern!(self.bound().py(), "get"), (key,))?.extract()? {
            None => Ok(None),
            Some(i) => Ok(Some(Self::Item::unchecked_from_bound(i))),
        }
    }

    fn get_index(&self, index: usize) -> PyResult<Option<Self::Item>> {
        match self.bound().call_method1(intern!(self.bound().py(), "__getitem__"), (index,)) {
            Ok(a) => Ok(Some(Self::Item::unchecked_from_bound(a.extract()?))),
            Err(e) if e.is_instance_of::<PyIndexError>(self.bound().py()) => Ok(None),
            Err(e) => Err(e),
        }
    }

    fn len(&self) -> PyResult<usize> {
        self.bound().len()
    }

    fn is_empty(&self) -> PyResult<bool> {
        Ok(self.len()? == 0)
    }

    fn iter(&self) -> BpyPropCollectionIterator<'py, Self::Item> {
        BpyPropCollectionIterator::new(self.bound().clone())
    }

    fn foreach_set(&mut self, target: <Self::Item as HasBpyPropCollectionTargets>::SetTarget) -> PyResult<()>
    where
        Self::Item: HasBpyPropCollectionTargets,
    {
        let py = self.bound().py();
        let attr = target.attribute_name();
        let values = target.values();
        // Zero-copy fast path: blender reads straight out of our memory
        // (rust bools are single 0/1 bytes so they can be exposed as '?').
        let call = |buf: &Bound<'py, PyAny>| {
            self.bound().call_method1(intern!(py, "foreach_set"), (&attr, buf)).map(|_| ())
        };
        let result = match &values {
            TargetValues::F32(v) => {
                with_foreach_buffer(py, v.as_ptr() as *mut u8, v.len(), 4, b"f\0", true, call)?
            }
            TargetValues::I32(v) => {
                with_foreach_buffer(py, v.as_ptr() as *mut u8, v.len(), 4, b"i\0", true, call)?
            }
            TargetValues::U32(v) => {
                with_foreach_buffer(py, v.as_ptr() as *mut u8, v.len(), 4, b"I\0", true, call)?
            }
            TargetValues::Bool(v) => {
                with_foreach_buffer(py, v.as_ptr() as *mut u8, v.len(), 1, b"?\0", true, call)?
            }
        };
        let buffer_err = match result {
            Ok(()) => return Ok(()),
            Err(e) => e,
        };
        // Fallback: boxed list for props whose raw type isn't f32/i32/bool
        // (blender rejects buffers of mismatched item size).
        let list = foreach_list(py, &values)?;
        self.bound().call_method1(intern!(py, "foreach_set"), (&attr, &list)).map_err(|e| {
            PyRuntimeError::new_err(format!(
                "BpyPropCollection::foreach_set {attr}: {e} (buffer fast path failed: {buffer_err})"
            ))
        })?;
        Ok(())
    }

    fn foreach_get(&self, target: &mut <Self::Item as HasBpyPropCollectionTargets>::GetTarget) -> PyResult<()>
    where
        Self::Item: HasBpyPropCollectionTargets,
    {
        let py = self.bound().py();
        let attr = target.attribute_name();
        // Zero-copy fast path: blender writes straight into rust memory.
        let call = |buf: &Bound<'py, PyAny>| {
            self.bound().call_method1(intern!(py, "foreach_get"), (&attr, buf)).map(|_| ())
        };
        // Fast path: blender writes directly into the target's storage for
        // the numeric kinds; bools stage through u8 (blender's bytes must be
        // checked before becoming rust bool).
        let buffer_result: Result<(), PyErr> = if let TargetValues::Bool(v) = target.values() {
            let mut staging = vec![0u8; v.len()];
            let r = with_foreach_buffer(py, staging.as_mut_ptr().cast(), staging.len(), 1, b"?\0", false, call)?;
            if r.is_ok() {
                let values = staging.iter().map(|&x| x != 0).collect();
                return target.set_values(OwnedTargetValues::Bool(values));
            }
            r
        } else {
            let r = match target.values_mut() {
                TargetValuesMut::F32(v) => {
                    with_foreach_buffer(py, v.as_mut_ptr().cast(), v.len(), 4, b"f\0", false, call)?
                }
                TargetValuesMut::I32(v) => {
                    with_foreach_buffer(py, v.as_mut_ptr().cast(), v.len(), 4, b"i\0", false, call)?
                }
                TargetValuesMut::U32(v) => {
                    with_foreach_buffer(py, v.as_mut_ptr().cast(), v.len(), 4, b"I\0", false, call)?
                }
                TargetValuesMut::Staged => unreachable!("Staged is only used for bool targets"),
            };
            if r.is_ok() {
                return Ok(());
            }
            r
        };
        let buffer_err = buffer_result.unwrap_err();
        // Fallback: boxed list for props whose raw type isn't f32/i32/bool.
        let list = foreach_list(py, &target.values())?;
        self.bound().call_method1(intern!(py, "foreach_get"), (&attr, &list)).map_err(|e| {
            PyRuntimeError::new_err(format!(
                "BpyPropCollection::foreach_get {attr}: {e} (buffer fast path failed: {buffer_err})"
            ))
        })?;
        target.set_values(foreach_read_list(&list, &target.values())?)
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

// Anonymous collections are all collections generically; named collection
// structs (e.g. BlendDataObjects) get generated impls instead.
impl<'py, A: BpyStruct<'py>> IsBpyPropCollection<'py> for BpyPropCollection<'py, A> {
    type Item = A;
}

impl<'a, 'py, A: BpyStruct<'py>> IntoIterator for &'a BpyPropCollection<'py, A> {
    type Item = PyResult<A>;
    type IntoIter = BpyPropCollectionIterator<'py, A>;
    fn into_iter(self) -> Self::IntoIter {
        self.iter()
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
