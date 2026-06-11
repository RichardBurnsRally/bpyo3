#![allow(non_camel_case_types)]
#![allow(non_snake_case)]
#![allow(unused_parens)]
#![allow(unused_variables)]

use pyo3::prelude::*;

mod traits;
mod generated;

pub use traits::*;
pub use generated::*;

pub struct Bpy<'py>(Bound<'py, PyModule>);
impl<'py> Bpy<'py> {
    /// Imports bpy, checking that the running blender matches the version
    /// the bindings were generated from. Lenient on the patch level: only
    /// major.minor must match.
    pub fn import(py: Python<'py>) -> PyResult<Self> {
        let bpy = Self::import_unchecked(py)?;
        let (major, minor, patch): (i64, i64, i64) =
            bpy.0.getattr("app")?.getattr("version")?.extract()?;
        let (gen_major, gen_minor, gen_patch) = GENERATED_FOR_BLENDER;
        if (major, minor) != (gen_major, gen_minor) {
            return Err(pyo3::exceptions::PyRuntimeError::new_err(format!(
                "blender version mismatch: bindings were generated for blender \
                 {gen_major}.{gen_minor}.{gen_patch} but this is blender \
                 {major}.{minor}.{patch} (use Bpy::import_unchecked to bypass)"
            )));
        }
        Ok(bpy)
    }

    /// Imports bpy without the version check.
    pub fn import_unchecked(py: Python<'py>) -> PyResult<Self> {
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