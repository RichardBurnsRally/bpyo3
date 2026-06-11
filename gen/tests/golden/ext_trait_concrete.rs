/// Members the Ext addon adds to [`Scene`].
pub trait SceneExtExt<'py>: BpyStruct<'py> {
    fn get_ext_setting(&self) -> PyResult<f32> {
        let x = self.bound().getattr(intern!(self.bound().py(), "ext_setting"))?;
        x.extract()
    }
    fn set_ext_setting(&self, v: f32) -> PyResult<()> {
        self.bound().setattr(intern!(self.bound().py(), "ext_setting"), v)
    }
}
impl<'py> SceneExtExt<'py> for Scene<'py> {}
