pub enum SomeThing<'py> {
    AThing(AThing<'py>),
    BThing(BThing<'py>),
    /// A subtype these bindings don't know (e.g. from an addon).
    Unknown(Bound<'py, PyAny>),
}
impl<'py> IsThing<'py> for SomeThing<'py> {}
impl<'py> SomeThing<'py> {
    fn from_bound_checked(raw: Bound<'py, PyAny>) -> PyResult<Self> {
        let variants: &[(&str, fn(Bound<'py, PyAny>) -> Self)] = &[
            ("AThing", |b| Self::AThing(AThing::unchecked_from_bound(b))),
            ("BThing", |b| Self::BThing(BThing::unchecked_from_bound(b))),
        ];
        let typ: String = raw.get_type().name()?.extract()?;
        for (name, ctor) in variants {
            if typ == *name {
                return Ok(ctor(raw));
            }
        }
        // Python-defined subclasses (e.g. addon types) don't match by
        // exact name; fall back to isinstance against bpy.types.
        if let Ok(types) = raw.py().import("bpy").and_then(|m| m.getattr("types")) {
            for (name, ctor) in variants {
                if let Ok(cls) = types.getattr(*name) {
                    if raw.is_instance(&cls).unwrap_or(false) {
                        return Ok(ctor(raw));
                    }
                }
            }
        }
        Ok(Self::Unknown(raw))
    }
}
impl<'py> BpyStruct<'py> for SomeThing<'py> {
    const PYTHON_TYPE: &'static str = "Thing";
    fn unchecked_from_bound(raw: Bound<'py, PyAny>) -> Self {
        Self::from_bound_checked(raw).unwrap()
    }
    fn bound(&self) -> &Bound<'py, PyAny> {
        match self {
            Self::AThing(x) => x.bound(),
            Self::BThing(x) => x.bound(),
            Self::Unknown(b) => b,
        }
    }
}
impl<'py> IntoPyObject<'py> for SomeThing<'py> {
    type Target = PyAny;
    type Output = Bound<'py, Self::Target>;
    type Error = PyErr;
    fn into_pyobject(self, py: Python<'py>) -> Result<Self::Output, Self::Error> {
        match self {
            Self::AThing(x) => x.into_pyobject(py),
            Self::BThing(x) => x.into_pyobject(py),
            Self::Unknown(b) => Ok(b),
        }
    }
}
impl<'py> FromPyObject<'_, 'py> for SomeThing<'py> {
    type Error = PyErr;
    fn extract(ob: Borrowed<'_, 'py, PyAny>) -> Result<Self, Self::Error> {
        Self::from_bound_checked(ob.to_owned())
    }
}
