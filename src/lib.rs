#![allow(non_camel_case_types)]
#![allow(non_snake_case)]
#![allow(unused_parens)]
#![allow(unused_variables)]
#![feature(associated_type_defaults)]
#![feature(iter_array_chunks)]

use pyo3::prelude::*;

mod traits;
mod generated;

pub use traits::*;
pub use generated::*;

pub struct Bpy(Py<PyAny>);
impl Bpy {
    pub fn import() -> PyResult<Bpy> {
        Python::with_gil(|py| {
            let bpy = PyModule::import_bound(py, "bpy")?.into();
            Ok(Bpy(bpy))
        })
    }
    pub fn data(&self) -> PyResult<BlendData> {
        Python::with_gil(|py| {
            let data = self.0.getattr(py, "data")?;
            Ok(BlendData(data))
        })
    }
    pub fn context(&self) -> PyResult<Context> {
        Python::with_gil(|py| {
            let context = self.0.getattr(py, "context")?;
            Ok(Context(context))
        })
    }
}
