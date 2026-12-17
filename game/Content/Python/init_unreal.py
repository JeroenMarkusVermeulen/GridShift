"""Build the reusable steel material on first editor startup. No downloads."""
import os
import unreal as u

def build_steel():
    assets = u.EditorAssetLibrary
    path = "/Game/Grid"
    if assets.does_asset_exist(path + "/M_Sector07"):
        return
    assets.make_directory(path)
    tools = u.AssetToolsHelpers.get_asset_tools()
    if not assets.does_asset_exist(path + "/Steel"):
        task = u.AssetImportTask()
        task.set_editor_property("filename", os.path.abspath(os.path.join(
            u.Paths.convert_relative_path_to_full(u.Paths.project_dir()), "Art", "Steel.png")))
        task.set_editor_property("destination_path", path)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", True)
        tools.import_asset_tasks([task])
    tex = assets.load_asset(path + "/Steel")
    if not tex:
        raise RuntimeError("Steel.png unavailable")
    mat = tools.create_asset("M_Sector07", path, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("two_sided", True)
    lib = u.MaterialEditingLibrary
    lib.set_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    def node(cls,x,y,**props):
        expr = lib.create_material_expression(mat, cls, x, y)
        for key, value in props.items():
            expr.set_editor_property(key, value)
        return expr
    def mul(a,b,x,y):
        m = node(u.MaterialExpressionMultiply,x,y)
        lib.connect_material_expressions(a,"",m,"A")
        lib.connect_material_expressions(b,"",m,"B")
        return m
    color = node(u.MaterialExpressionVectorParameter,-1000,0,parameter_name="Color",
                 default_value=u.LinearColor(1,1,1,1))
    glow = node(u.MaterialExpressionScalarParameter,-1000,440,parameter_name="Glow",default_value=0.0)
    grain = node(u.MaterialExpressionTextureSample,-1000,-380,texture=tex)
    gain = node(u.MaterialExpressionConstant,-1000,-530,r=4.2)
    vertex = node(u.MaterialExpressionVertexColor,-720,-50)
    patina = mul(mul(grain,gain,-730,-335),vertex,-510,-185)
    paint = mul(patina,color,-265,-80)
    # A little indirect fill compensates for the unbaked level on lower GPU settings.
    ambient = node(u.MaterialExpressionConstant,-1000,620,r=0.075)
    add = node(u.MaterialExpressionAdd,-460,540)
    lib.connect_material_expressions(mul(color,glow,-710,397),"",add,"A")
    lib.connect_material_expressions(mul(paint,ambient,-710,615),"",add,"B")
    for expr, prop in [
        (paint,u.MaterialProperty.MP_BASE_COLOR),
        (add,u.MaterialProperty.MP_EMISSIVE_COLOR),
        (node(u.MaterialExpressionScalarParameter,-390,110,parameter_name="Metallic",default_value=.48),u.MaterialProperty.MP_METALLIC),
        (node(u.MaterialExpressionScalarParameter,-390,230,parameter_name="Roughness",default_value=.34),u.MaterialProperty.MP_ROUGHNESS)]:
        if not lib.connect_material_property(expr,"",prop):
            raise RuntimeError("Material connection failed")
    lib.recompile_material(mat)
    assets.save_loaded_asset(mat,False)
    u.log("GridShift Sector07 material ready")

try:
    build_steel()
except Exception as error:
    u.log_warning("GridShift material setup failed. Engine fallback available. " + str(error))

