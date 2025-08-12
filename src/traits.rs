use std::marker::PhantomData;

use pyo3::prelude::*;
use pyo3::types::PyList;
use pyo3::exceptions::{PyIndexError, PyRuntimeError, PyStopIteration};

use crate::NodeSocket;


pub trait IntoItems<A> {
    const INTO_ITEMS: A;
}

pub trait BpyStruct: ToPyObject {
    const PYTHON_TYPE: &'static str;
    fn to_py_any(&self) -> &Py<PyAny>;
    fn unchecked_from_py_any(raw: Py<PyAny>) -> Self;

    fn from_py_any(raw: Py<PyAny>) -> PyResult<Self> where Self: Sized {
        Python::with_gil(|py| {
            //let typ = raw.bind(py).get_type().name()?.to_string();
            //if Self::PYTHON_TYPE != typ {
            //    panic!("{:?}", PyTypeError::new_err(format!("Expected type '{}' but got '{}'", Self::PYTHON_TYPE, &typ)));
            //    Err(PyTypeError::new_err(format!("Expected type '{}' but got '{}'", Self::PYTHON_TYPE, &typ)))
            //} else {
                Ok(Self::unchecked_from_py_any(raw))
            //}
        })
    }

    fn set_prop<V: ToPyObject>(&self, key: &str, value: V) -> PyResult<()> {
        Python::with_gil(|py| {
            let obj = self.to_object(py);
            obj.bind(py).set_item(key, value)?;
            Ok(())
        })
    }

    fn as_pointer(&self) -> PyResult<usize> {
        Python::with_gil(|py| {
            self.to_py_any().call_method0(py, "as_pointer")?.extract(py)
        })
    }
}

pub struct BpyPropCollectionIterator<A> {
    phantom: PhantomData<A>,
    iterator: Py<PyAny>,
}

impl<A: BpyStruct> Iterator for BpyPropCollectionIterator<A> {
    type Item = A;
    fn next(&mut self) -> Option<A> {
        Python::with_gil(|py| {
            match self.iterator.call_method0(py, "__next__") {
                // TODO no unwrap
                Ok(x) => Some(A::unchecked_from_py_any(x)),
                Err(e) if e.is_instance_of::<PyStopIteration>(py) => None,
                // TODO no panic
                Err(e) => panic!("{e}"),
            }
        })
    }
}

pub trait HasBpyPropCollectionTargets {
    type GetTarget: BpyPropCollectionTarget;
    type SetTarget: BpyPropCollectionTarget;
}

pub trait BpyPropCollectionTarget {
    fn attribute_name(&self) -> String;
    fn to_pylist<'py>(&self, py: Python<'py>) -> Bound<'py, PyList>;
    fn set_from_pylist<'py>(&mut self, py: Bound<'py, PyList>) -> PyResult<()>;
}

pub trait IsBpyPropCollection: BpyStruct {
    type Item: HasBpyPropCollectionTargets + BpyStruct;

    fn get(&self, key: &str) -> PyResult<Option<Self::Item>> {
        Python::with_gil(|py| {
            match self.to_py_any().call_method1(py, "get", (key,))?.extract(py)? {
                None => Ok(None),
                Some(i) => Ok(Some(Self::Item::from_py_any(i)?)),
            }
        })
    }

    fn get_index(&self, index: usize) -> PyResult<Option<Self::Item>> {
        Python::with_gil(|py| {
            match self.to_py_any().call_method1(py, "__getitem__", (index,)) {
                Ok(a) => Ok(Some(Self::Item::from_py_any(a.extract(py)?)?)),
                Err(e) if e.is_instance_of::<PyIndexError>(py) => Ok(None),
                Err(e) => Err(e),
            }
        })
    }

    fn len(&self) -> PyResult<usize> {
        Python::with_gil(|py| {
            let builtins = PyModule::import_bound(py, "builtins")?;
            builtins.call_method1("len", (self.to_py_any(),))?.extract()
        })
    }

    fn iter(&self) -> PyResult<BpyPropCollectionIterator<Self::Item>> {
        let iterator = Python::with_gil(|py| {
            self.to_py_any().call_method0(py, "__iter__")
        })?;
        Ok(BpyPropCollectionIterator { phantom: PhantomData, iterator })
    }

    fn foreach_set(&mut self, target: <Self::Item as HasBpyPropCollectionTargets>::SetTarget) -> PyResult<()> {
        Python::with_gil(|py| {
            let attr = target.attribute_name();
            let arr = target.to_pylist(py);
            self.to_py_any().call_method1(py, "foreach_set", (&attr, &arr)).map_err(|e| {
                PyRuntimeError::new_err(format!("BpyPropCollection::foreach_set {attr}: {e}"))
            })?;
            Ok(())
        })
    }

    fn foreach_get(&self, target: &mut <Self::Item as HasBpyPropCollectionTargets>::GetTarget) -> PyResult<()> {
        Python::with_gil(|py| {
            let attr = target.attribute_name();
            let arr = target.to_pylist(py);
            self.to_py_any().call_method1(py, "foreach_get", (&attr, &arr)).map_err(|e| {
                PyRuntimeError::new_err(format!("BpyPropCollection::foreach_get {attr}: {e}"))
            })?;
            target.set_from_pylist(arr)?;
            Ok(())
        })
    }
}

pub struct BpyPropCollection<A>(PhantomData<A>, Py<PyAny>);

impl<'py, A> FromPyObject<'py> for BpyPropCollection<A> {
    fn extract_bound(ob: &Bound<'py, PyAny>) -> PyResult<Self> {
        Ok(Self(PhantomData, FromPyObject::extract_bound(ob)?))
    }
}

impl<A> ToPyObject for BpyPropCollection<A> {
    fn to_object(&self, py: Python<'_>) -> PyObject {
        self.1.to_object(py)
    }
}

impl<A> BpyStruct for BpyPropCollection<A> {
    const PYTHON_TYPE: &'static str = "bpy_prop_collection";
    fn to_py_any(&self) -> &Py<PyAny> {
        &self.1
    }
    fn unchecked_from_py_any(raw: Py<PyAny>) -> Self {
        Self(PhantomData, raw)
    }
}

pub trait IndexedNodeSocket {
    type SocketType: BpyStruct;
    fn socket_index(self) -> usize;
}

pub trait HasInputSocket<S>
where
    Self: BpyStruct,
    S: IndexedNodeSocket,
{
    fn get_input(&self, socket: S) -> PyResult<S::SocketType> {
        Python::with_gil(|py| {
            let inputs = self.to_py_any().getattr(py, "inputs")?;
            let socket = inputs.bind(py).get_item(socket.socket_index())?;
            Ok(S::SocketType::unchecked_from_py_any(socket.into()))
        })
    }
}

pub trait HasOutputSocket<S>
where
    Self: BpyStruct,
    S: IndexedNodeSocket,
{
    fn get_output(&self, socket: S) -> PyResult<S::SocketType> {
        Python::with_gil(|py| {
            let outputs = self.to_py_any().getattr(py, "outputs")?;
            let socket = outputs.bind(py).get_item(socket.socket_index())?;
            Ok(S::SocketType::unchecked_from_py_any(socket.into()))
        })
    }
}

pub struct SocketIndex(pub usize);

impl IndexedNodeSocket for SocketIndex {
    type SocketType = NodeSocket;
    fn socket_index(self) -> usize {
        self.0
    }
}

impl<A: BpyStruct> HasOutputSocket<SocketIndex> for A {}
impl<A: BpyStruct> HasInputSocket<SocketIndex> for A {}
