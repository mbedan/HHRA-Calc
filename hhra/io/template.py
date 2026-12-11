"""Build the concentration data input template (spec: Input data template)."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter


def build_template(path="data_template.xlsx"):
    """Write the Excel data template with dropdowns and example rows."""
    wb = Workbook()
    ws = wb.active; ws.title = "Data"
    fields = [
     ("site_id",True,"Site identifier; one site per run in v1"),
     ("exposure_unit",True,"Area an EPC is computed over"),
     ("medium",True,"Pick from list"),
     ("location_id",True,""),
     ("sample_id",True,""),
     ("sample_date",True,"YYYY-MM-DD"),
     ("depth_top_ft",False,"ft bgs (soil/sediment)"),
     ("depth_bottom_ft",False,"ft bgs (soil/sediment)"),
     ("sample_type",True,"N normal, FD field duplicate, FR field replicate, QC blank"),
     ("parent_sample_id",False,"For FD/FR: the normal sample it duplicates"),
     ("fraction",False,"T total, D dissolved (water)"),
     ("cas_rn",True,"Join key to parameter libraries"),
     ("analyte",True,"As reported by lab"),
     ("result",True,"Detected value, or reporting limit for a non-detect"),
     ("units",True,"Pick from list; converted to standard units"),
     ("detect_flag",True,"Y or N"),
     ("lab_qualifier",False,"e.g. J, U"),
     ("validation_qualifier",False,"e.g. J, UJ, R (R results are dropped)"),
     ("mdl",False,"Method detection limit"),
     ("rl",False,"Reporting limit"),
     ("method",False,"e.g. 8260D, 6020B"),
     ("exclude",False,"Y drops this row (e.g. soil later excavated)"),
     ("exclude_reason",False,"Required when exclude = Y"),
    ]
    hdr_fill = PatternFill("solid", fgColor="1F3864"); opt_fill = PatternFill("solid", fgColor="5B7DB1")
    thin = Side(style="thin", color="BFBFBF")
    for i,(f,req,note) in enumerate(fields,1):
        c = ws.cell(1,i,f+("*" if req else ""))
        c.font = Font(bold=True,color="FFFFFF"); c.fill = hdr_fill if req else opt_fill
        c.alignment = Alignment(horizontal="center",vertical="center",wrap_text=True)
        n = ws.cell(2,i,note); n.font = Font(italic=True,size=9,color="595959"); n.alignment=Alignment(wrap_text=True,vertical="top")
        ws.column_dimensions[get_column_letter(i)].width = max(12,len(f)+4)
    ws.row_dimensions[2].height = 42
    ex = [
     ["SITE-01","EU-1","Surface soil","SB-01","SB-01-0.5","2026-05-14",0,0.5,"N","", "T","71-43-2","Benzene",0.012,"mg/kg","Y","J","J",0.002,0.005,"8260D","",""],
     ["SITE-01","EU-1","Surface soil","SB-01","SB-01-0.5-FD","2026-05-14",0,0.5,"FD","SB-01-0.5","T","71-43-2","Benzene",0.005,"mg/kg","N","U","U",0.002,0.005,"8260D","",""],
     ["SITE-01","EU-1","Surface soil","SB-02","SB-02-0.5","2026-05-14",0,0.5,"N","", "T","7440-38-2","Arsenic",8.4,"mg/kg","Y","","",0.1,0.5,"6020B","",""],
     ["SITE-01","EU-1","Groundwater","MW-01","MW-01-20260520","2026-05-20","","","N","", "T","79-01-6","Trichloroethene",3.2,"ug/L","Y","","",0.2,0.5,"8260D","",""],
     ["SITE-01","EU-1","Sub-slab soil gas","SS-01","SS-01-20260521","2026-05-21","","","N","", "","79-01-6","Trichloroethene",45,"ug/m3","Y","","",1,2,"TO-15","",""],
    ]
    for r,row in enumerate(ex,3):
        for c,v in enumerate(row,1):
            cell = ws.cell(r,c,v); cell.border = Border(top=thin,bottom=thin,left=thin,right=thin)
    ws.freeze_panes = "A3"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(fields))}2"

    L = wb.create_sheet("Lists")
    lists = {
     "medium":["Surface soil","Subsurface soil","Sediment","Surface water","Groundwater","Tap water","Soil gas","Sub-slab soil gas","Indoor air","Outdoor air","Crawlspace air"],
     "sample_type":["N","FD","FR","QC"],
     "fraction":["T","D"],
     "units":["mg/kg","ug/kg","ng/kg","mg/L","ug/L","ng/L","ug/m3","mg/m3","ppbv"],
     "detect_flag":["Y","N"],
     "standard_units":["Soil, sediment: mg/kg","Water: ug/L","Air, soil gas: ug/m3"],
    }
    for j,(k,vals) in enumerate(lists.items(),1):
        L.cell(1,j,k).font = Font(bold=True)
        L.column_dimensions[get_column_letter(j)].width = 24
        for i,v in enumerate(vals,2): L.cell(i,j,v)
    col = {f:i for i,(f,_,_) in enumerate(fields,1)}
    for k,j in [("medium",1),("sample_type",2),("fraction",3),("units",4),("detect_flag",5)]:
        n = len(lists[k]); lc = get_column_letter(j)
        dv = DataValidation(type="list", formula1=f"=Lists!${lc}$2:${lc}${n+1}", allow_blank=True)
        dv.error = f"Pick a {k} from the list"; dv.showErrorMessage = True
        ws.add_data_validation(dv); c = get_column_letter(col[k]); dv.add(f"{c}3:{c}50000")

    R = wb.create_sheet("README", 0)
    lines = [
     ("HHRA Calculator - Concentration Data Template (v1 draft)", True),
     ("One row per sample result, all media in one table (long format).", False),
     ("Dark blue headers (*) are required; light blue headers are optional but used when present.", False),
     ("Row 2 holds field notes; enter data from row 3. Example rows can be deleted.", False),
     ("Non-detects: detect_flag = N and result = the reporting limit.", False),
     ("Field duplicates: sample_type = FD and parent_sample_id = the normal sample.", False),
     ("Validation qualifier R = rejected; those rows are dropped and logged.", False),
     ("Standard units after conversion: soil/sediment mg/kg, water ug/L, air/soil gas ug/m3.", False),
     ("cas_rn is the join key to the toxicity, exposure and chemical-property libraries.", False),
    ]
    for i,(t,b) in enumerate(lines,1):
        R.cell(i,1,t).font = Font(bold=b, size=13 if b else 11)
    R.column_dimensions["A"].width = 100
    wb.save(path)
    return Path(path)
