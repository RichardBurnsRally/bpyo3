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

pub struct Bpy<'py>(Bound<'py, PyModule>);
impl<'py> Bpy<'py> {
    pub fn import(py: Python<'py>) -> PyResult<Self> {
        let bpy = PyModule::import(py, "bpy")?;
        Ok(Bpy(bpy))
    }
    pub fn data(&self) -> PyResult<BlendData<'py>> {
        let data = self.0.getattr("data")?;
        Ok(BlendData(data))
    }
    pub fn context(&self) -> PyResult<Context<'py>> {
        let context = self.0.getattr("context")?;
        Ok(Context(context))
    }
}

fn test() -> PyResult<()> {
    Python::attach(|py| {
        let bpy = Bpy::import(py)?;
        let mesh = bpy.data()?.get_meshes()?.new("CubeMesh")?;
        let obj = bpy.data()?.get_objects()?.new("Cube", Some(&mesh))?;
        Ok(())
    })
}