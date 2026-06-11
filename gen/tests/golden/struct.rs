bpy_struct!(
    /// A widget datablock.
    Widget, WidgetPy, "Widget"
);
impl<'py> Widget<'py> {
    /// Where it is.
    pub fn get_location(&self) -> PyResult<[f32; 3]> {
        let x = self.bound().getattr("location")?;
        x.extract()
    }
    /// Where it is.
    pub fn set_location(&self, v: [f32; 3]) -> PyResult<()> {
        self.bound().setattr("location", v)
    }
    pub fn get_count(&self) -> PyResult<i32> {
        let x = self.bound().getattr("count")?;
        x.extract()
    }
    pub fn get_type(&self) -> PyResult<String> {
        let x = self.bound().getattr("type")?;
        x.extract()
    }
    pub fn get_thing(&self) -> PyResult<SomeThing<'py>> {
        let x = self.bound().getattr("thing")?;
        if x.is_none() {
            return Err(PyValueError::new_err(format!("{}.thing: unexpected None for non-nullable property", Self::PYTHON_TYPE)));
        }
        x.extract()
    }
    pub fn set_thing<T>(&self, v: &T) -> PyResult<()>
    where
        T: IsThing<'py>,
    {
        self.bound().setattr("thing", v.bound())
    }
    pub fn get_gadget(&self) -> PyResult<Option<Gadget<'py>>> {
        let x = self.bound().getattr("gadget")?;
        x.extract()
    }
    pub fn set_gadget(&self, v: Option<&Gadget<'py>>) -> PyResult<()> {
        self.bound().setattr("gadget", v)
    }
    pub fn get_gadgets(&self) -> PyResult<BpyPropCollection<'py, Gadget<'py>>> {
        let x = self.bound().getattr("gadgets")?;
        x.extract()
    }
    /// Frob the widget.
    pub fn frob<T0>(
        &self,
        name: &str,
        thing: &T0,
        strength: Option<f32>,
    ) -> PyResult<Gadget<'py>>
    where
        T0: IsThing<'py>,
    {
        let py = self.bound().py();
        let args = (
            name,
            thing.bound(),
        );
        let kwargs = PyDict::new(py);
        if let Some(v) = strength {
            kwargs.set_item("strength", v)?;
        }
        let result = self.bound().call_method("frob", args, Some(&kwargs))?;
        Ok(result.extract()?)
    }
}
