#[derive(Clone, Copy, Debug, PartialEq, Hash, Eq)]
pub enum WidgetKind {
    /// An ordinary widget.
    Plain,
    N3D,
    Custom,
}
impl WidgetKind {
    /// The python identifier for this enum value.
    pub fn to_py_name(self) -> &'static str {
        match self {
            Self::Plain => "PLAIN",
            Self::N3D => "3D",
            Self::Custom => "Custom",
        }
    }
}
impl std::fmt::Display for WidgetKind {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str(self.to_py_name())
    }
}
impl std::str::FromStr for WidgetKind {
    type Err = PyErr;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s {
            "PLAIN" => Ok(Self::Plain),
            "3D" => Ok(Self::N3D),
            "Custom" => Ok(Self::Custom),
            _ => Err(PyValueError::new_err(format!("invalid WidgetKind: '{s}'"))),
        }
    }
}
impl<'a, 'py> FromPyObject<'a, 'py> for WidgetKind {
    type Error = PyErr;
    fn extract(ob: Borrowed<'a, 'py, PyAny>) -> Result<Self, <Self as FromPyObject<'a, 'py>>::Error> {
        let str = ob.extract::<PyBackedStr>()?;
        str.parse()
    }
}
impl<'a, 'py> IntoPyObject<'py> for &'a WidgetKind {
    type Target = PyString;
    type Output = Bound<'py, <Self as IntoPyObject<'py>>::Target>;
    type Error = PyErr;
    fn into_pyobject(self, py: Python<'py>) -> Result<<Self as IntoPyObject<'py>>::Output, <Self as IntoPyObject<'py>>::Error> {
        Ok(PyString::new(py, self.to_py_name()))
    }
}
impl<'py> IntoPyObject<'py> for WidgetKind {
    type Target = PyString;
    type Output = Bound<'py, <Self as IntoPyObject<'py>>::Target>;
    type Error = PyErr;
    fn into_pyobject(self, py: Python<'py>) -> Result<<Self as IntoPyObject<'py>>::Output, <Self as IntoPyObject<'py>>::Error> {
        Ok(PyString::new(py, self.to_py_name()))
    }
}
