"""追加 NET-12107 到 NET-12732 这 50 条。已写入的规格、空号和待核行不改。"""
from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models.device_spec import DeviceSpecField, DeviceSpecProduct
from app.models.network_pricing import NetworkDevice

ROOT = Path(__file__).resolve().parents[2]
EXCEL = ROOT / "outputs" / "规格补采_修改映射表_网络_20261215.xlsx"
FONT = Font(name="Arial", size=10)
WRAP = Alignment(wrap_text=True, vertical="top")
BATCH = "网络规格补采20261218-b152"
START = 7469
MISS = "中关村检索没有打开这一款的参数页，京东打开是验证页，太平洋检索没有打开这一款的参数页。"

FROZEN = (
    list(range(46538, 46555)) + list(range(46572, 46578)) + list(range(46579, 46822))
    + list(range(46823, 46839)) + list(range(46840, 46893)) + list(range(46894, 46968))
    + list(range(46970, 47364)) + list(range(47365, 47385)) + list(range(47386, 47487))
    + [47488, 47489, 47490] + list(range(47491, 47508)) + list(range(47509, 47516))
    + list(range(47516, 47533))
    + list(range(47533, 47539)) + list(range(47540, 47557)) + [47558] + list(range(47560, 47563))
    + [47563, 47564, 47566, 47567] + list(range(47568, 47591)) + list(range(47591, 47615))
    + list(range(47615, 47633))
    + [47633, 47634] + list(range(47637, 47649)) + [47650, 47651, 47653]
    + list(range(47654, 47670)) + list(range(47670, 47699)) + list(range(47699, 47745))
    + list(range(47745, 47764))
)
GAPS = list(range(46555, 46572)) + [46578, 46822, 46839, 46893, 46968, 46969, 47364, 47385, 47487, 47508, 47539, 47557, 47559, 47565, 47635, 47636, 47649, 47652]
HELD = (
    "NET-04268", "NET-04610", "NET-04614", "NET-04649", "NET-04654", "NET-04655",
    "NET-04829", "NET-04844", "NET-04946", "NET-04963", "NET-05192", "NET-05197",
    "NET-05293", "NET-05317", "NET-05343", "NET-05344", "NET-05354", "NET-05466",
    "NET-05474", "NET-05547", "NET-05659", "NET-05734", "NET-05792", "NET-05824",
    "NET-05859", "NET-05958", "NET-05974", "NET-06002", "NET-06061", "NET-06097",
    "NET-06100", "NET-06101", "NET-06148", "NET-06149", "NET-06230", "NET-06231",
    "NET-06251", "NET-06255", "NET-06274", "NET-06278", "NET-06279", "NET-06280",
    "NET-06281", "NET-06286", "NET-06344", "NET-06349", "NET-06432", "NET-06433",
    "NET-06459", "NET-06511", "NET-06549", "NET-06569", "NET-06675",
    "NET-06761", "NET-06765", "NET-06769", "NET-06773", "NET-06777",
    "NET-06838", "NET-06870", "NET-06973", "NET-06977", "NET-06978",
    "NET-07109", "NET-07111", "NET-07112", "NET-07187", "NET-07189", "NET-08081", "NET-08542",
    "NET-08575", "NET-08583", "NET-08584", "NET-08588", "NET-08591", "NET-08592", "NET-08595", "NET-08596", "NET-08597", "NET-08598", "NET-08611", "NET-08614", "NET-08781", "NET-08840", "NET-08855",
    "NET-09043", "NET-09045", "NET-09047", "NET-09052", "NET-09060", "NET-09064", "NET-09066", "NET-09069", "NET-09070", "NET-09080", "NET-09127", "NET-09246", "NET-09251",
    "NET-09583", "NET-09613", "NET-09730", "NET-09735", "NET-09764",
    "NET-09766", "NET-09767", "NET-09780", "NET-09781",
    "NET-09824", "NET-09825", "NET-09827", "NET-09829",
    "NET-09833", "NET-09834", "NET-09835", "NET-09836", "NET-09837", "NET-09838", "NET-09839", "NET-09840",
    "NET-09849", "NET-09851", "NET-09865", "NET-09866", "NET-09868", "NET-09869", "NET-09894", "NET-09897",
    "NET-09900", "NET-09902", "NET-09906", "NET-09909", "NET-09910",
    "NET-10101", "NET-10111", "NET-10121", "NET-10125",
    "NET-10314", "NET-10320", "NET-10334", "NET-10337", "NET-10358", "NET-10359",
    "NET-10383", "NET-10386", "NET-10400", "NET-10403", "NET-10426",
    "NET-10468", "NET-10470", "NET-10478", "NET-10479", "NET-10480", "NET-10507",
    "NET-10563", "NET-10573",
    "NET-10610", "NET-10611", "NET-10612", "NET-10613", "NET-10614", "NET-10615",
    "NET-10676", "NET-10678",
    "NET-10736", "NET-10748",
    "NET-10808", "NET-10809", "NET-10810", "NET-10811", "NET-10815",
    "NET-10833", "NET-10834", "NET-10835", "NET-10836",
    "NET-10870", "NET-10878", "NET-10895", "NET-10897", "NET-10899",
    "NET-10929", "NET-10930", "NET-10931", "NET-10932", "NET-10933",
    "NET-10934", "NET-10935", "NET-10936", "NET-10937", "NET-10938",
    "NET-10963", "NET-10995", "NET-11025",
    "NET-11091", "NET-11097", "NET-11098", "NET-11102", "NET-11122", "NET-11133", "NET-11134",
    "NET-11144", "NET-11146", "NET-11147",
    "NET-11171", "NET-11172", "NET-11175", "NET-11176", "NET-11177", "NET-11178", "NET-11179",
    "NET-11180", "NET-11181", "NET-11184", "NET-11194", "NET-11195", "NET-11196", "NET-11197",
    "NET-11227",
    "NET-11242", "NET-11266", "NET-11267", "NET-11268", "NET-11269", "NET-11270",
    "NET-11273", "NET-11282", "NET-11288", "NET-11301", "NET-11324",
    "NET-11346", "NET-11360", "NET-11438", "NET-11449", "NET-11452", "NET-11453",
    "NET-11454", "NET-11456", "NET-11457", "NET-11458", "NET-11459", "NET-11480",
    "NET-11495",
    "NET-11502", "NET-11523", "NET-11524", "NET-11532", "NET-11557", "NET-11558",
    "NET-11562", "NET-11575", "NET-11578", "NET-11580", "NET-11582", "NET-11583",
    "NET-11585", "NET-11586", "NET-11589", "NET-11590", "NET-11593", "NET-11595",
    "NET-11596", "NET-11599",
    "NET-11605", "NET-11610", "NET-11611", "NET-11618", "NET-11625", "NET-11626",
    "NET-11627", "NET-11629", "NET-11630", "NET-11632", "NET-11633", "NET-11634",
    "NET-11635", "NET-11637", "NET-11639", "NET-11640", "NET-11642", "NET-11647",
    "NET-11648", "NET-11649", "NET-11651", "NET-11652", "NET-11657", "NET-11658",
    "NET-11662", "NET-11665", "NET-11670", "NET-11671", "NET-11673",
    "NET-11674", "NET-11676", "NET-11678", "NET-11684", "NET-11685", "NET-11689",
    "NET-11696", "NET-11703", "NET-11704", "NET-11705", "NET-11707", "NET-11709",
    "NET-11713", "NET-11714", "NET-11716", "NET-11717", "NET-11718", "NET-11719",
    "NET-11720", "NET-11728", "NET-11729", "NET-11731", "NET-11741", "NET-11744",
    "NET-11745", "NET-11746", "NET-11747", "NET-11751", "NET-11752", "NET-11754",
    "NET-11755", "NET-11757", "NET-11774", "NET-11780", "NET-11781", "NET-11784",
    "NET-11785", "NET-11789", "NET-11790", "NET-11796",
    "NET-11801", "NET-11809",
    "NET-11863", "NET-11868", "NET-11874", "NET-11875", "NET-11880",
    "NET-11895", "NET-11897", "NET-11904", "NET-11905", "NET-11906",
    "NET-11907", "NET-11908", "NET-12094", "NET-12106",
)
NE = ("NET-04754", "NET-04755", "NET-04756", "NET-04757")
KEEP_FIELDS = (47288, 47315, 47322, 47323, 47324, 47355) + tuple(range(47342, 47364)) + tuple(range(47365, 47385)) + tuple(range(47386, 47487)) + (47488, 47489, 47490) + tuple(range(47491, 47508)) + tuple(range(47509, 47516)) + tuple(range(47516, 47533)) + tuple(range(47533, 47539)) + tuple(range(47540, 47557)) + (47558,) + tuple(range(47560, 47563)) + (47563, 47564, 47566, 47567) + tuple(range(47568, 47591)) + tuple(range(47591, 47615)) + tuple(range(47615, 47633)) + (47633, 47634) + tuple(range(47637, 47649)) + (47650, 47651, 47653) + tuple(range(47654, 47670)) + tuple(range(47670, 47699)) + tuple(range(47699, 47745)) + tuple(range(47745, 47764))

SKIP = {
    "NET-12113": 41541,
    "NET-12114": 41516,
    "NET-12115": 41500,
    "NET-12117": 41588,
    "NET-12122": 41555,
    "NET-12126": 41687,
    "NET-12127": 41617,
    "NET-12128": 41523,
    "NET-12129": 41580,
    "NET-12130": 41581,
    "NET-12131": 41774,
    "NET-12132": 41573,
    "NET-12133": 41574,
    "NET-12134": 41575,
    "NET-12135": 41576,
    "NET-12136": 41577,
    "NET-12137": 41578,
    "NET-12138": 41524,
    "NET-12139": 41525,
    "NET-12140": 41542,
    "NET-12141": 41543,
    "NET-12142": 41517,
    "NET-12143": 41501,
    "NET-12144": 41502,
    "NET-12145": 41485,
    "NET-12146": 41486,
    "NET-12149": 38335,
    "NET-12150": 38336,
    "NET-12151": 38269,
    "NET-12152": 38311,
    "NET-12153": 38312,
    "NET-12154": 38270,
    "NET-12155": 38271,
    "NET-12156": 38237,
    "NET-12157": 38238,
    "NET-12158": 38019,
    "NET-12159": 38020,
    "NET-12160": 38021,
    "NET-12161": 38022,
    "NET-12162": 38023,
    "NET-12163": 38024,
    "NET-12164": 37997,
    "NET-12165": 37998,
    "NET-12166": 37999,
    "NET-12167": 38001,
    "NET-12168": 38945,
    "NET-12169": 38792,
    "NET-12170": 38793,
    "NET-12171": 38794,
    "NET-12172": 38795,
    "NET-12173": 38796,
    "NET-12174": 38797,
    "NET-12175": 38798,
    "NET-12176": 38799,
    "NET-12177": 38800,
    "NET-12178": 38801,
    "NET-12179": 38802,
    "NET-12180": 38803,
    "NET-12181": 38804,
    "NET-12182": 38805,
    "NET-12183": 38806,
    "NET-12184": 38807,
    "NET-12185": 38808,
    "NET-12186": 38809,
    "NET-12187": 38810,
    "NET-12188": 38811,
    "NET-12189": 38812,
    "NET-12190": 38813,
    "NET-12191": 38814,
    "NET-12192": 38815,
    "NET-12193": 38816,
    "NET-12194": 38817,
    "NET-12195": 38818,
    "NET-12196": 38819,
    "NET-12197": 38820,
    "NET-12198": 38821,
    "NET-12199": 38822,
    "NET-12200": 38679,
    "NET-12201": 38680,
    "NET-12202": 38681,
    "NET-12203": 38682,
    "NET-12204": 38683,
    "NET-12205": 38684,
    "NET-12206": 38685,
    "NET-12207": 38686,
    "NET-12208": 38687,
    "NET-12209": 38688,
    "NET-12210": 38689,
    "NET-12211": 38690,
    "NET-12212": 38691,
    "NET-12213": 38692,
    "NET-12214": 38693,
    "NET-12215": 38694,
    "NET-12216": 38695,
    "NET-12217": 38696,
    "NET-12218": 38697,
    "NET-12219": 38698,
    "NET-12220": 38699,
    "NET-12221": 38700,
    "NET-12222": 38701,
    "NET-12223": 38702,
    "NET-12224": 38703,
    "NET-12225": 38518,
    "NET-12226": 38519,
    "NET-12227": 38520,
    "NET-12228": 38521,
    "NET-12229": 38522,
    "NET-12230": 38523,
    "NET-12231": 38524,
    "NET-12232": 38525,
    "NET-12233": 38526,
    "NET-12234": 38527,
    "NET-12235": 38489,
    "NET-12236": 38490,
    "NET-12237": 38491,
    "NET-12238": 38492,
    "NET-12239": 38493,
    "NET-12240": 38494,
    "NET-12241": 38495,
    "NET-12242": 38496,
    "NET-12243": 38497,
    "NET-12244": 38456,
    "NET-12245": 38457,
    "NET-12246": 38458,
    "NET-12247": 38459,
    "NET-12248": 38460,
    "NET-12266": 42918,
    "NET-12267": 42959,
    "NET-12271": 42727,
    "NET-12276": 42349,
    "NET-12278": 42325,
    "NET-12280": 42676,
    "NET-12281": 42522,
    "NET-12282": 42490,
    "NET-12283": 42429,
    "NET-12284": 42098,
    "NET-12285": 42099,
    "NET-12286": 42723,
    "NET-12287": 41149,
    "NET-12288": 41928,
    "NET-12289": 41929,
    "NET-12290": 41952,
    "NET-12291": 41951,
    "NET-12292": 41948,
    "NET-12293": 41950,
    "NET-12294": 41953,
    "NET-12295": 41526,
    "NET-12296": 41527,
    "NET-12297": 41528,
    "NET-12298": 41529,
    "NET-12299": 41530,
    "NET-12300": 41868,
    "NET-12302": 43153,
    "NET-12303": 43115,
    "NET-12304": 43104,
    "NET-12305": 43081,
    "NET-12306": 43062,
    "NET-12307": 41872,
    "NET-12308": 41128,
    "NET-12309": 41104,
    "NET-12310": 41138,
    "NET-12311": 41137,
    "NET-12312": 41101,
    "NET-12313": 41069,
    "NET-12314": 41131,
    "NET-12315": 41129,
    "NET-12316": 40674,
    "NET-12317": 41562,
    "NET-12318": 41550,
    "NET-12319": 41548,
    "NET-12320": 41538,
    "NET-12321": 43089,
    "NET-12322": 43090,
    "NET-12323": 43120,
    "NET-12324": 43213,
    "NET-12325": 43188,
    "NET-12326": 43168,
    "NET-12327": 43250,
    "NET-12328": 43191,
    "NET-12329": 43192,
    "NET-12330": 41713,
    "NET-12331": 43158,
    "NET-12332": 43157,
    "NET-12333": 43159,
    "NET-12334": 43154,
    "NET-12335": 43140,
    "NET-12336": 43141,
    "NET-12337": 43142,
    "NET-12338": 43143,
    "NET-12339": 43144,
    "NET-12340": 43145,
    "NET-12341": 43146,
    "NET-12342": 43147,
    "NET-12343": 43148,
    "NET-12344": 43149,
    "NET-12345": 43155,
    "NET-12346": 43126,
    "NET-12347": 43121,
    "NET-12348": 43122,
    "NET-12349": 43123,
    "NET-12350": 43108,
    "NET-12351": 43109,
    "NET-12352": 43063,
    "NET-12353": 43053,
    "NET-12354": 43082,
    "NET-12355": 43068,
    "NET-12356": 43057,
    "NET-12357": 43051,
    "NET-12358": 43079,
    "NET-12359": 43041,
    "NET-12360": 43042,
    "NET-12361": 43083,
    "NET-12362": 43084,
    "NET-12363": 43071,
    "NET-12364": 43072,
    "NET-12365": 43064,
    "NET-12366": 43058,
    "NET-12367": 43049,
    "NET-12368": 43059,
    "NET-12369": 43164,
    "NET-12370": 43161,
    "NET-12371": 43163,
    "NET-12372": 43162,
    "NET-12376": 43133,
    "NET-12377": 43130,
    "NET-12378": 43152,
    "NET-12379": 43156,
    "NET-12380": 43119,
    "NET-12381": 43150,
    "NET-12382": 43129,
    "NET-12383": 43132,
    "NET-12384": 43106,
    "NET-12385": 43107,
    "NET-12386": 41933,
    "NET-12387": 41934,
    "NET-12388": 43165,
    "NET-12389": 41935,
    "NET-12390": 41936,
    "NET-12391": 41937,
    "NET-12392": 41938,
    "NET-12393": 43131,
    "NET-12394": 43127,
    "NET-12395": 43091,
    "NET-12396": 43085,
    "NET-12397": 43075,
    "NET-12398": 43151,
    "NET-12399": 43134,
    "NET-12400": 43073,
    "NET-12401": 43065,
    "NET-12402": 43066,
    "NET-12403": 43061,
    "NET-12404": 43076,
    "NET-12405": 43074,
    "NET-12406": 43047,
    "NET-12407": 43048,
    "NET-12408": 43046,
    "NET-12409": 43038,
    "NET-12410": 43037,
    "NET-12411": 43124,
    "NET-12412": 43125,
    "NET-12413": 43086,
    "NET-12414": 43077,
    "NET-12415": 43069,
    "NET-12416": 43067,
    "NET-12417": 43087,
    "NET-12418": 43078,
    "NET-12419": 43054,
    "NET-12420": 43088,
    "NET-12421": 43060,
    "NET-12422": 43055,
    "NET-12423": 43056,
    "NET-12424": 43052,
    "NET-12425": 43050,
    "NET-12426": 43043,
    "NET-12427": 43044,
    "NET-12431": 41117,
    "NET-12432": 41118,
    "NET-12433": 41119,
    "NET-12434": 41120,
    "NET-12435": 41121,
    "NET-12436": 41122,
    "NET-12437": 41091,
    "NET-12438": 41092,
    "NET-12439": 41093,
    "NET-12440": 41094,
    "NET-12441": 41095,
    "NET-12442": 41096,
    "NET-12443": 41097,
    "NET-12444": 41098,
    "NET-12445": 41099,
    "NET-12446": 41100,
    "NET-12447": 40961,
    "NET-12448": 40962,
    "NET-12449": 40963,
    "NET-12450": 40755,
    "NET-12451": 40756,
    "NET-12452": 40757,
    "NET-12453": 40840,
    "NET-12454": 40841,
    "NET-12455": 40842,
    "NET-12456": 40843,
    "NET-12457": 40844,
    "NET-12458": 40845,
    "NET-12459": 40758,
    "NET-12460": 40759,
    "NET-12461": 40760,
    "NET-12462": 40761,
    "NET-12463": 40762,
    "NET-12464": 40763,
    "NET-12465": 40764,
    "NET-12466": 40765,
    "NET-12467": 40766,
    "NET-12468": 40767,
    "NET-12469": 40643,
    "NET-12470": 40644,
    "NET-12471": 40645,
    "NET-12472": 40646,
    "NET-12473": 40647,
    "NET-12474": 40648,
    "NET-12475": 40649,
    "NET-12476": 40650,
    "NET-12477": 40651,
    "NET-12478": 40652,
    "NET-12479": 40653,
    "NET-12480": 40654,
    "NET-12481": 40655,
    "NET-12482": 40656,
    "NET-12483": 40657,
    "NET-12484": 40658,
    "NET-12485": 40659,
    "NET-12486": 40660,
    "NET-12487": 40661,
    "NET-12488": 40662,
    "NET-12489": 40663,
    "NET-12490": 40664,
    "NET-12491": 40665,
    "NET-12492": 40666,
    "NET-12493": 40667,
    "NET-12494": 40668,
    "NET-12495": 40669,
    "NET-12496": 40670,
    "NET-12497": 40584,
    "NET-12498": 40585,
    "NET-12499": 40586,
    "NET-12500": 40587,
    "NET-12501": 40588,
    "NET-12502": 40589,
    "NET-12503": 40590,
    "NET-12504": 40591,
    "NET-12505": 40249,
    "NET-12506": 40250,
    "NET-12507": 40251,
    "NET-12508": 40252,
    "NET-12509": 40253,
    "NET-12510": 38851,
    "NET-12511": 40254,
    "NET-12512": 40255,
    "NET-12513": 40256,
    "NET-12514": 40257,
    "NET-12515": 40258,
    "NET-12516": 40259,
    "NET-12517": 40973,
    "NET-12518": 40260,
    "NET-12519": 40261,
    "NET-12520": 40262,
    "NET-12521": 40263,
    "NET-12522": 40264,
    "NET-12523": 40265,
    "NET-12524": 40266,
    "NET-12525": 40137,
    "NET-12526": 41783,
    "NET-12527": 40138,
    "NET-12528": 40139,
    "NET-12529": 40140,
    "NET-12530": 40141,
    "NET-12531": 40142,
    "NET-12532": 40143,
    "NET-12533": 40144,
    "NET-12534": 40040,
    "NET-12535": 41775,
    "NET-12536": 41776,
    "NET-12537": 40041,
    "NET-12538": 40042,
    "NET-12539": 40043,
    "NET-12540": 40044,
    "NET-12541": 40045,
    "NET-12542": 40046,
    "NET-12543": 40047,
    "NET-12544": 40048,
    "NET-12545": 40049,
    "NET-12546": 40050,
    "NET-12547": 40051,
    "NET-12548": 40052,
    "NET-12549": 40053,
    "NET-12550": 40054,
    "NET-12551": 40055,
    "NET-12552": 40056,
    "NET-12553": 40057,
    "NET-12554": 40058,
    "NET-12555": 40059,
    "NET-12556": 40060,
    "NET-12557": 40061,
    "NET-12558": 40062,
    "NET-12559": 40063,
    "NET-12560": 40064,
    "NET-12561": 39984,
    "NET-12562": 39877,
    "NET-12563": 39878,
    "NET-12564": 39879,
    "NET-12565": 39880,
    "NET-12566": 39881,
    "NET-12567": 39761,
    "NET-12568": 39762,
    "NET-12569": 39763,
    "NET-12570": 39764,
    "NET-12571": 39765,
    "NET-12572": 39766,
    "NET-12573": 39767,
    "NET-12574": 39768,
    "NET-12575": 39769,
    "NET-12576": 39770,
    "NET-12577": 39675,
    "NET-12578": 39676,
    "NET-12579": 39677,
    "NET-12580": 39678,
    "NET-12581": 39624,
    "NET-12582": 39625,
    "NET-12583": 39626,
    "NET-12584": 39627,
    "NET-12585": 39628,
    "NET-12586": 39629,
    "NET-12587": 39630,
    "NET-12588": 39631,
    "NET-12589": 39632,
    "NET-12590": 39633,
    "NET-12591": 39634,
    "NET-12592": 39635,
    "NET-12593": 39636,
    "NET-12594": 39637,
    "NET-12595": 39638,
    "NET-12596": 39639,
    "NET-12597": 39640,
    "NET-12598": 39641,
    "NET-12599": 39642,
    "NET-12600": 39643,
    "NET-12601": 39644,
    "NET-12602": 39645,
    "NET-12603": 39646,
    "NET-12604": 39647,
    "NET-12605": 39648,
    "NET-12606": 39649,
    "NET-12607": 39650,
    "NET-12608": 39651,
    "NET-12609": 39652,
    "NET-12610": 39653,
    "NET-12611": 39654,
    "NET-12612": 39655,
    "NET-12613": 39656,
    "NET-12614": 39657,
    "NET-12615": 39658,
    "NET-12616": 39659,
    "NET-12617": 39660,
    "NET-12618": 39661,
    "NET-12619": 39662,
    "NET-12620": 39663,
    "NET-12621": 39664,
    "NET-12622": 39665,
    "NET-12623": 39666,
    "NET-12624": 39667,
    "NET-12625": 39668,
    "NET-12626": 39669,
    "NET-12627": 39605,
    "NET-12628": 39606,
    "NET-12629": 39607,
    "NET-12630": 40768,
    "NET-12631": 39608,
    "NET-12632": 39609,
    "NET-12633": 39610,
    "NET-12634": 40897,
    "NET-12635": 40977,
    "NET-12636": 39611,
    "NET-12637": 39612,
    "NET-12638": 39613,
    "NET-12639": 40592,
    "NET-12640": 39614,
    "NET-12641": 39615,
    "NET-12642": 39616,
    "NET-12643": 40769,
    "NET-12644": 40846,
    "NET-12645": 41660,
    "NET-12646": 41642,
    "NET-12647": 39235,
    "NET-12648": 39236,
    "NET-12649": 39237,
    "NET-12650": 39238,
    "NET-12651": 39239,
    "NET-12652": 39240,
    "NET-12653": 39241,
    "NET-12654": 39242,
    "NET-12655": 39243,
    "NET-12656": 39244,
    "NET-12657": 39245,
    "NET-12658": 39246,
    "NET-12659": 38946,
    "NET-12660": 38947,
    "NET-12661": 38948,
    "NET-12662": 38949,
    "NET-12663": 38950,
    "NET-12664": 38951,
    "NET-12665": 38952,
    "NET-12666": 38953,
    "NET-12667": 38954,
    "NET-12668": 38955,
    "NET-12669": 38956,
    "NET-12670": 38957,
    "NET-12671": 38958,
    "NET-12672": 38959,
    "NET-12673": 38960,
    "NET-12674": 38961,
    "NET-12675": 38962,
    "NET-12676": 38963,
    "NET-12677": 38964,
    "NET-12678": 38965,
    "NET-12679": 38966,
    "NET-12680": 38967,
    "NET-12681": 38968,
    "NET-12682": 38969,
    "NET-12683": 38970,
    "NET-12684": 38971,
    "NET-12685": 38972,
    "NET-12686": 38973,
    "NET-12687": 38974,
    "NET-12688": 38975,
    "NET-12689": 38976,
    "NET-12690": 38977,
    "NET-12691": 38978,
    "NET-12692": 38979,
    "NET-12693": 38980,
    "NET-12694": 38981,
    "NET-12695": 38982,
    "NET-12696": 38983,
    "NET-12697": 38984,
    "NET-12698": 38985,
    "NET-12699": 38986,
    "NET-12700": 38987,
    "NET-12701": 38988,
    "NET-12702": 38989,
    "NET-12703": 38990,
    "NET-12704": 38991,
    "NET-12705": 38528,
    "NET-12706": 38992,
    "NET-12707": 38993,
    "NET-12708": 38994,
    "NET-12709": 38498,
    "NET-12710": 38417,
    "NET-12711": 38499,
    "NET-12712": 38995,
    "NET-12713": 38996,
    "NET-12714": 38352,
    "NET-12715": 38500,
    "NET-12716": 38391,
    "NET-12717": 38321,
    "NET-12718": 38392,
    "NET-12719": 38501,
    "NET-12720": 38322,
    "NET-12721": 38502,
    "NET-12722": 38353,
    "NET-12723": 38503,
    "NET-12724": 41643,
    "NET-12725": 41601,
    "NET-12726": 41644,
    "NET-12727": 41618,
    "NET-12728": 38393,
    "NET-12729": 38272,
    "NET-12730": 38239,
    "NET-12731": 38394,
}
SKIP_RACK = {
    "NET-12113": 3.0,
    "NET-12114": 7.0,
    "NET-12115": 13.0,
    "NET-12117": 1.0,
    "NET-12122": 5.0,
    "NET-12126": 1.0,
    "NET-12127": 2.0,
    "NET-12128": 16.0,
    "NET-12129": 1.0,
    "NET-12130": 1.0,
    "NET-12131": 1.0,
    "NET-12132": 2.0,
    "NET-12133": 2.0,
    "NET-12134": 2.0,
    "NET-12135": 2.0,
    "NET-12136": 2.0,
    "NET-12137": 2.0,
    "NET-12138": 3.0,
    "NET-12139": 3.0,
    "NET-12140": 3.0,
    "NET-12141": 3.0,
    "NET-12142": None,
    "NET-12143": None,
    "NET-12144": None,
    "NET-12145": None,
    "NET-12146": None,
    "NET-12149": None,
    "NET-12150": None,
    "NET-12151": None,
    "NET-12152": 2.0,
    "NET-12153": 2.0,
    "NET-12154": 2.0,
    "NET-12155": 2.0,
    "NET-12156": 2.0,
    "NET-12157": 2.0,
    "NET-12158": 13.0,
    "NET-12159": 13.0,
    "NET-12160": 13.0,
    "NET-12161": 13.0,
    "NET-12162": 13.0,
    "NET-12163": 13.0,
    "NET-12164": 21.0,
    "NET-12165": 21.0,
    "NET-12166": 21.0,
    "NET-12167": 21.0,
    "NET-12168": 1.0,
    "NET-12169": 1.0,
    "NET-12170": 1.0,
    "NET-12171": 1.0,
    "NET-12172": 1.0,
    "NET-12173": 1.0,
    "NET-12174": 1.0,
    "NET-12175": 1.0,
    "NET-12176": 1.0,
    "NET-12177": 1.0,
    "NET-12178": 1.0,
    "NET-12179": 1.0,
    "NET-12180": 1.0,
    "NET-12181": 1.0,
    "NET-12182": 1.0,
    "NET-12183": 1.0,
    "NET-12184": 1.0,
    "NET-12185": 1.0,
    "NET-12186": 1.0,
    "NET-12187": 1.0,
    "NET-12188": 1.0,
    "NET-12189": 1.0,
    "NET-12190": 1.0,
    "NET-12191": 1.0,
    "NET-12192": 1.0,
    "NET-12193": 1.0,
    "NET-12194": 1.0,
    "NET-12195": 1.0,
    "NET-12196": 1.0,
    "NET-12197": 1.0,
    "NET-12198": 1.0,
    "NET-12199": 1.0,
    "NET-12200": 1.0,
    "NET-12201": 1.0,
    "NET-12202": 1.0,
    "NET-12203": 1.0,
    "NET-12204": 1.0,
    "NET-12205": 1.0,
    "NET-12206": 1.0,
    "NET-12207": 1.0,
    "NET-12208": 1.0,
    "NET-12209": 1.0,
    "NET-12210": 1.0,
    "NET-12211": 1.0,
    "NET-12212": 1.0,
    "NET-12213": 1.0,
    "NET-12214": 1.0,
    "NET-12215": 1.0,
    "NET-12216": 1.0,
    "NET-12217": 1.0,
    "NET-12218": 1.0,
    "NET-12219": 1.0,
    "NET-12220": 1.0,
    "NET-12221": 1.0,
    "NET-12222": 1.0,
    "NET-12223": 1.0,
    "NET-12224": 1.0,
    "NET-12225": 1.0,
    "NET-12226": 1.0,
    "NET-12227": 1.0,
    "NET-12228": 1.0,
    "NET-12229": 1.0,
    "NET-12230": 1.0,
    "NET-12231": 1.0,
    "NET-12232": 1.0,
    "NET-12233": 1.0,
    "NET-12234": 1.0,
    "NET-12235": 1.0,
    "NET-12236": 1.0,
    "NET-12237": 1.0,
    "NET-12238": 1.0,
    "NET-12239": 1.0,
    "NET-12240": 1.0,
    "NET-12241": 1.0,
    "NET-12242": 1.0,
    "NET-12243": 1.0,
    "NET-12244": None,
    "NET-12245": None,
    "NET-12246": None,
    "NET-12247": None,
    "NET-12248": None,
    "NET-12266": None,
    "NET-12267": None,
    "NET-12271": None,
    "NET-12276": 1.0,
    "NET-12278": None,
    "NET-12280": None,
    "NET-12281": None,
    "NET-12282": None,
    "NET-12283": None,
    "NET-12284": None,
    "NET-12285": None,
    "NET-12286": None,
    "NET-12287": 1.0,
    "NET-12288": None,
    "NET-12289": None,
    "NET-12290": None,
    "NET-12291": None,
    "NET-12292": None,
    "NET-12293": None,
    "NET-12294": None,
    "NET-12295": None,
    "NET-12296": None,
    "NET-12297": None,
    "NET-12298": None,
    "NET-12299": None,
    "NET-12300": None,
    "NET-12302": None,
    "NET-12303": None,
    "NET-12304": None,
    "NET-12305": None,
    "NET-12306": None,
    "NET-12307": None,
    "NET-12308": None,
    "NET-12309": None,
    "NET-12310": None,
    "NET-12311": None,
    "NET-12312": None,
    "NET-12313": None,
    "NET-12314": None,
    "NET-12315": None,
    "NET-12316": None,
    "NET-12317": None,
    "NET-12318": None,
    "NET-12319": None,
    "NET-12320": None,
    "NET-12321": None,
    "NET-12322": None,
    "NET-12323": None,
    "NET-12324": None,
    "NET-12325": None,
    "NET-12326": None,
    "NET-12327": None,
    "NET-12328": None,
    "NET-12329": None,
    "NET-12330": None,
    "NET-12331": None,
    "NET-12332": None,
    "NET-12333": None,
    "NET-12334": None,
    "NET-12335": None,
    "NET-12336": 1.0,
    "NET-12337": 1.0,
    "NET-12338": 1.0,
    "NET-12339": 1.0,
    "NET-12340": 1.0,
    "NET-12341": 1.0,
    "NET-12342": 1.0,
    "NET-12343": 1.0,
    "NET-12344": None,
    "NET-12345": None,
    "NET-12346": 3.0,
    "NET-12347": None,
    "NET-12348": 3.0,
    "NET-12349": 3.0,
    "NET-12350": 5.0,
    "NET-12351": 5.0,
    "NET-12352": None,
    "NET-12353": None,
    "NET-12354": None,
    "NET-12355": None,
    "NET-12356": None,
    "NET-12357": None,
    "NET-12358": None,
    "NET-12359": None,
    "NET-12360": None,
    "NET-12361": None,
    "NET-12362": None,
    "NET-12363": None,
    "NET-12364": None,
    "NET-12365": None,
    "NET-12366": None,
    "NET-12367": None,
    "NET-12368": None,
    "NET-12369": None,
    "NET-12370": None,
    "NET-12371": None,
    "NET-12372": None,
    "NET-12376": None,
    "NET-12377": None,
    "NET-12378": None,
    "NET-12379": None,
    "NET-12380": None,
    "NET-12381": None,
    "NET-12382": None,
    "NET-12383": None,
    "NET-12384": None,
    "NET-12385": None,
    "NET-12386": None,
    "NET-12387": None,
    "NET-12388": None,
    "NET-12389": None,
    "NET-12390": None,
    "NET-12391": None,
    "NET-12392": None,
    "NET-12393": None,
    "NET-12394": None,
    "NET-12395": None,
    "NET-12396": None,
    "NET-12397": None,
    "NET-12398": None,
    "NET-12399": None,
    "NET-12400": None,
    "NET-12401": None,
    "NET-12402": None,
    "NET-12403": None,
    "NET-12404": None,
    "NET-12405": None,
    "NET-12406": None,
    "NET-12407": None,
    "NET-12408": None,
    "NET-12409": None,
    "NET-12410": None,
    "NET-12411": None,
    "NET-12412": None,
    "NET-12413": 20.0,
    "NET-12414": 20.0,
    "NET-12415": 10.0,
    "NET-12416": 10.0,
    "NET-12417": 4.0,
    "NET-12418": 8.0,
    "NET-12419": 31.0,
    "NET-12420": 12.0,
    "NET-12421": 25.0,
    "NET-12422": 41.0,
    "NET-12423": 41.0,
    "NET-12424": 41.0,
    "NET-12425": 41.0,
    "NET-12426": 41.0,
    "NET-12427": 41.0,
    "NET-12431": None,
    "NET-12432": None,
    "NET-12433": None,
    "NET-12434": None,
    "NET-12435": None,
    "NET-12436": None,
    "NET-12437": None,
    "NET-12438": None,
    "NET-12439": None,
    "NET-12440": None,
    "NET-12441": None,
    "NET-12442": None,
    "NET-12443": None,
    "NET-12444": None,
    "NET-12445": None,
    "NET-12446": None,
    "NET-12447": None,
    "NET-12448": None,
    "NET-12449": None,
    "NET-12450": None,
    "NET-12451": None,
    "NET-12452": None,
    "NET-12453": None,
    "NET-12454": None,
    "NET-12455": None,
    "NET-12456": None,
    "NET-12457": None,
    "NET-12458": None,
    "NET-12459": None,
    "NET-12460": None,
    "NET-12461": None,
    "NET-12462": None,
    "NET-12463": None,
    "NET-12464": None,
    "NET-12465": None,
    "NET-12466": None,
    "NET-12467": None,
    "NET-12468": None,
    "NET-12469": None,
    "NET-12470": None,
    "NET-12471": None,
    "NET-12472": None,
    "NET-12473": None,
    "NET-12474": None,
    "NET-12475": None,
    "NET-12476": None,
    "NET-12477": None,
    "NET-12478": None,
    "NET-12479": None,
    "NET-12480": None,
    "NET-12481": None,
    "NET-12482": None,
    "NET-12483": None,
    "NET-12484": None,
    "NET-12485": None,
    "NET-12486": None,
    "NET-12487": None,
    "NET-12488": None,
    "NET-12489": None,
    "NET-12490": None,
    "NET-12491": None,
    "NET-12492": None,
    "NET-12493": None,
    "NET-12494": None,
    "NET-12495": None,
    "NET-12496": None,
    "NET-12497": None,
    "NET-12498": None,
    "NET-12499": None,
    "NET-12500": None,
    "NET-12501": None,
    "NET-12502": None,
    "NET-12503": None,
    "NET-12504": None,
    "NET-12505": None,
    "NET-12506": None,
    "NET-12507": None,
    "NET-12508": None,
    "NET-12509": None,
    "NET-12510": None,
    "NET-12511": None,
    "NET-12512": None,
    "NET-12513": None,
    "NET-12514": None,
    "NET-12515": None,
    "NET-12516": None,
    "NET-12517": None,
    "NET-12518": None,
    "NET-12519": None,
    "NET-12520": None,
    "NET-12521": None,
    "NET-12522": None,
    "NET-12523": None,
    "NET-12524": None,
    "NET-12525": None,
    "NET-12526": None,
    "NET-12527": None,
    "NET-12528": None,
    "NET-12529": None,
    "NET-12530": None,
    "NET-12531": None,
    "NET-12532": None,
    "NET-12533": None,
    "NET-12534": None,
    "NET-12535": None,
    "NET-12536": None,
    "NET-12537": None,
    "NET-12538": None,
    "NET-12539": None,
    "NET-12540": None,
    "NET-12541": None,
    "NET-12542": None,
    "NET-12543": None,
    "NET-12544": None,
    "NET-12545": None,
    "NET-12546": None,
    "NET-12547": None,
    "NET-12548": None,
    "NET-12549": None,
    "NET-12550": None,
    "NET-12551": None,
    "NET-12552": None,
    "NET-12553": None,
    "NET-12554": None,
    "NET-12555": None,
    "NET-12556": None,
    "NET-12557": None,
    "NET-12558": None,
    "NET-12559": None,
    "NET-12560": None,
    "NET-12561": None,
    "NET-12562": None,
    "NET-12563": None,
    "NET-12564": None,
    "NET-12565": None,
    "NET-12566": None,
    "NET-12567": None,
    "NET-12568": None,
    "NET-12569": None,
    "NET-12570": None,
    "NET-12571": None,
    "NET-12572": None,
    "NET-12573": None,
    "NET-12574": None,
    "NET-12575": None,
    "NET-12576": None,
    "NET-12577": 1.0,
    "NET-12578": 1.0,
    "NET-12579": None,
    "NET-12580": None,
    "NET-12581": None,
    "NET-12582": None,
    "NET-12583": None,
    "NET-12584": None,
    "NET-12585": None,
    "NET-12586": None,
    "NET-12587": None,
    "NET-12588": None,
    "NET-12589": None,
    "NET-12590": None,
    "NET-12591": None,
    "NET-12592": None,
    "NET-12593": None,
    "NET-12594": None,
    "NET-12595": None,
    "NET-12596": None,
    "NET-12597": None,
    "NET-12598": None,
    "NET-12599": None,
    "NET-12600": None,
    "NET-12601": None,
    "NET-12602": None,
    "NET-12603": None,
    "NET-12604": None,
    "NET-12605": None,
    "NET-12606": None,
    "NET-12607": None,
    "NET-12608": None,
    "NET-12609": None,
    "NET-12610": None,
    "NET-12611": None,
    "NET-12612": None,
    "NET-12613": None,
    "NET-12614": None,
    "NET-12615": None,
    "NET-12616": None,
    "NET-12617": None,
    "NET-12618": None,
    "NET-12619": None,
    "NET-12620": None,
    "NET-12621": None,
    "NET-12622": None,
    "NET-12623": None,
    "NET-12624": None,
    "NET-12625": None,
    "NET-12626": None,
    "NET-12627": None,
    "NET-12628": None,
    "NET-12629": None,
    "NET-12630": None,
    "NET-12631": None,
    "NET-12632": None,
    "NET-12633": None,
    "NET-12634": None,
    "NET-12635": None,
    "NET-12636": None,
    "NET-12637": None,
    "NET-12638": None,
    "NET-12639": None,
    "NET-12640": None,
    "NET-12641": None,
    "NET-12642": None,
    "NET-12643": None,
    "NET-12644": None,
    "NET-12645": None,
    "NET-12646": None,
    "NET-12647": None,
    "NET-12648": None,
    "NET-12649": None,
    "NET-12650": None,
    "NET-12651": None,
    "NET-12652": None,
    "NET-12653": None,
    "NET-12654": None,
    "NET-12655": None,
    "NET-12656": None,
    "NET-12657": None,
    "NET-12658": None,
    "NET-12659": None,
    "NET-12660": None,
    "NET-12661": None,
    "NET-12662": None,
    "NET-12663": None,
    "NET-12664": None,
    "NET-12665": None,
    "NET-12666": None,
    "NET-12667": None,
    "NET-12668": None,
    "NET-12669": None,
    "NET-12670": None,
    "NET-12671": None,
    "NET-12672": None,
    "NET-12673": None,
    "NET-12674": None,
    "NET-12675": None,
    "NET-12676": None,
    "NET-12677": None,
    "NET-12678": None,
    "NET-12679": None,
    "NET-12680": None,
    "NET-12681": None,
    "NET-12682": None,
    "NET-12683": None,
    "NET-12684": None,
    "NET-12685": None,
    "NET-12686": None,
    "NET-12687": None,
    "NET-12688": None,
    "NET-12689": None,
    "NET-12690": None,
    "NET-12691": None,
    "NET-12692": None,
    "NET-12693": None,
    "NET-12694": None,
    "NET-12695": None,
    "NET-12696": None,
    "NET-12697": None,
    "NET-12698": None,
    "NET-12699": None,
    "NET-12700": None,
    "NET-12701": None,
    "NET-12702": None,
    "NET-12703": None,
    "NET-12704": None,
    "NET-12705": 1.0,
    "NET-12706": 1.0,
    "NET-12707": 2.0,
    "NET-12708": 2.0,
    "NET-12709": 1.0,
    "NET-12710": 1.0,
    "NET-12711": 1.0,
    "NET-12712": 1.0,
    "NET-12713": 1.0,
    "NET-12714": 1.0,
    "NET-12715": 1.0,
    "NET-12716": 1.0,
    "NET-12717": 1.0,
    "NET-12718": 1.0,
    "NET-12719": 1.0,
    "NET-12720": 1.0,
    "NET-12721": 1.0,
    "NET-12722": 1.0,
    "NET-12723": 1.0,
    "NET-12724": None,
    "NET-12725": None,
    "NET-12726": None,
    "NET-12727": None,
    "NET-12728": None,
    "NET-12729": None,
    "NET-12730": None,
    "NET-12731": None,
}

PORT_47322 = "千兆以太网接口GE0、GE1、GE2、GE3～GE14、GE15～GE26，光模块接口SFP27"


def zol(keyword: str) -> str:
    return "http://search.zol.com.cn/s/all.php?keyword=" + quote(keyword)


def exact(standard_id, model, brand, url, summary, basis, fields, site, pdf=None):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "完全匹配",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": pdf,
        "level": "A", "channel": "官网", "method": "官网文档/型号精确匹配",
        "note": "只抄标题正好是这一款的那一列或订货行。", "confidence": "高",
        "source_kind": "官网", "source_name": site, "site": site,
    }


def third(standard_id, model, brand, url, summary, basis, fields, source):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "三方",
        "url": url, "summary": summary, "basis": basis, "fields": fields, "pdf": None,
        "level": "C", "channel": "三方", "method": "三方参数页/型号精确匹配",
        "note": "标题与型号一致，低置信度。", "confidence": "低",
        "source_kind": "三方", "source_name": source, "site": source,
    }


def miss(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "仍未找到",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def review(standard_id, model, brand, url, basis):
    return {
        "standard_id": standard_id, "model": model, "brand": brand, "disposition": "待核",
        "url": url, "basis": basis, "fields": [], "pdf": None,
    }


def port(value):
    return ("接口", "端口", value)


def power(value):
    return ("功耗", "设备功耗", value)


def tall(value):
    return ("外观", "机箱高度", value)


JN = "瞻博网络/Juniper"
GW = "震有科技/GENEW"
ZB = "智博通/ZBT"
ZC = "中创信测/ZCTT"
CT = "中国电信/China Telecom"
NP = "中科网威/Netpower"
ZT = "中兴/ZTE"
EOL = "https://www.juniper.net/support/pdf/eol/eos-q42017.pdf"

ROWS = [
    miss("NET-12107", "MAG2600", JN, zol("MAG2600"),
         "瞻博客访问彩页订货行写了MAG2600，但没有写固定口或U。560 W和750 W是电源模块额定输出，不是整机功耗。没有并进MAG4610、MAG4611、MAG6610或MAG6611。"),
    miss("NET-12108", "MAG4610", JN, zol("MAG4610"),
         "瞻博客访问彩页订货行写了MAG4610，但没有写固定口或U。没有并进MAG2600、MAG4611、MAG6610或MAG6611。"),
    miss("NET-12109", "MAG4611", JN, zol("MAG4611"),
         "瞻博这次没有打开标题正好是MAG4611的规格列、订货行或手册。没有并进MAG2600、MAG4610、MAG6610或MAG6611。"),
    miss("NET-12110", "MAG6610", JN, zol("MAG6610"),
         "瞻博客访问彩页订货行写了MAG6610，并写MAG-PS661 560 W AC power supply。这是电源模块额定输出，不是整机功耗，也没有写固定口或U。没有并进MAG2600、MAG4610、MAG4611或MAG6611。"),
    miss("NET-12111", "MAG6611", JN, zol("MAG6611"),
         "瞻博客访问彩页订货行写了MAG6611，并写MAG-PS662 750 W AC power supply。这是电源模块额定输出，不是整机功耗，也没有写固定口或U。没有并进MAG2600、MAG4610、MAG4611或MAG6610。"),
    review("NET-12112", "MX10", JN, "https://www.juniper.net/documentation/us/en/hardware/mx5-mx10-mx40-mx80/mx5-mx10-mx40-mx80.pdf",
           "瞻博硬件手册写MX10 router: Allows usage of the MIC slot labeled 1/MIC 0, which comes prepopulated with the Gigabit Ethernet MIC with SFP and the second MIC slot labeled 1/MIC 1。中文彩页同一系列句写MX80、MX40、MX10和MX5具有两个固定的10GbE接口。两份官网文档同一栏对不上，整条待核，口数和机箱高度没有写入。MIC插槽不是固定口。没有并进MX40、MX5或MX80，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。"),
    exact("NET-12116", "MX104", JN, "https://www.juniper.net/documentation/us/en/hardware/mx104/mx104.pdf",
          "four built-in 10-Gigabit Ethernet SFP+ ports；3.5 rack units (U)",
          "瞻博硬件手册标题正好是MX104。The chassis also has four built-in 10-Gigabit Ethernet SFP+ ports and four slots that accept Modular Interface Cards。The router is environmentally hardened and is 3.5 rack units (U)。机箱高度只放进规格正文，空的rack_units没有补。MIC插槽不是固定口。交流典型功耗600 W，直流典型功耗625 W，交流和直流功耗不同，写了口数，没有写功耗。电源800 W输出不是整机功耗。没有并进MX10、MX204、MX304、MX40或MX480，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。",
          [port("four built-in 10-Gigabit Ethernet SFP+ ports"), tall("3.5 rack units (U)")], "Juniper", "network/juniper-mx104.pdf"),
    review("NET-12118", "MX2008", JN, "https://www.juniper.net/documentation/us/en/hardware/mx2008/mx2008.pdf",
           "瞻博硬件手册写The MX2008 router is 24 rack units (U) tall，机箱带标准理线架高42 in。同一手册又写机架导轨必须容纳chassis external dimensions: 59.50 in. high，并有一句obstructs the 34-U rack space。同一份文档高度对不上，整条待核，机箱高度没有写入。线卡插槽不是固定口。没有并进MX2010或MX2020，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。"),
    exact("NET-12119", "MX2010", JN, "https://www.juniper.net/documentation/us/en/hardware/mx2010/topics/concept/mx2010-description.html",
          "34 rack units (U)",
          "瞻博硬件概述标题正好是MX2010。The MX2010 router is 34 rack units (U) tall。机箱高度只放进规格正文，空的rack_units没有补。线卡插槽不是固定口。页面没有写整机功耗。没有并进MX2008或MX2020，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。",
          [tall("34 rack units (U)")], "Juniper"),
    exact("NET-12120", "MX2020", JN, "https://www.juniper.net/documentation/us/en/quick-start/hardware/qsg/mx2020/mx2020.pdf",
          "45 rack units (U)",
          "瞻博快速安装手册标题正好是MX2020。The MX2020 Universal Routing Platform with the standard cable manager is 45 rack units (U) tall。机箱高度只放进规格正文，空的rack_units没有补。线卡插槽不是固定口。没有并进MX2008或MX2010，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。",
          [tall("45 rack units (U)")], "Juniper", "network/juniper-mx2020-qsg.pdf"),
    exact("NET-12121", "MX204", JN, "https://www.juniper.net/documentation/us/en/hardware/mx204/mx204.pdf",
          "four rate-selectable ports that can be configured as 100-Gigabit Ethernet ports or 40-Gigabit Ethernet ports；eight 10-Gigabit Ethernet ports；240 W typical / 280 W maximum；one rack unit (1 U)",
          "瞻博硬件手册标题正好是MX204。The MX204 has four rate-selectable ports that can be configured as 100-Gigabit Ethernet ports or 40-Gigabit Ethernet ports。The MX204 also has eight 10-Gigabit Ethernet ports。The MX204 router is compact and one rack unit (1 U) tall。交流和直流Fully loaded都是240 W typical、280 W maximum，所以写了功耗。机箱高度只放进规格正文，空的rack_units没有补。Console、管理口、USB和定时口不是固定口。电源650 W输出不是整机功耗。没有并进MX104、MX304、MX40或MX480，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。",
          [port("four rate-selectable ports that can be configured as 100-Gigabit Ethernet ports or 40-Gigabit Ethernet ports；eight 10-Gigabit Ethernet ports"), power("240 W typical / 280 W maximum"), tall("one rack unit (1 U)")], "Juniper", "network/juniper-mx204.pdf"),
    exact("NET-12123", "MX304", JN, "https://networkingdocs.hpe.com/documentation/us/en/hardware/mx304/mx304.pdf",
          "2 U",
          "瞻博硬件手册标题正好是MX304。The MX304 is a compact 2 U router。物理规格写3.5 in. (8.89 cm; 2 U)。机箱高度只放进规格正文，空的rack_units没有补。LMIC插槽不是固定口。Maximum thermal output 1200 W是散热，不是整机功耗。日文彩页标题写成MX10008，没有使用。没有并进MX204、MX40或MX480，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。",
          [tall("2 U")], "Juniper", "network/juniper-mx304.pdf"),
    exact("NET-12124", "MX40", JN, "https://networkingdocs.hpe.com/documentation/en_US/release-independent/junos/information-products/topic-collections/hardware/mx-series/mx5-mx10-mx40-mx80/hwguide/mx5-mx10-mx40-mx80.pdf",
          "ports 0 and 1 of the built-in 10-Gigabit Ethernet MIC；two rack units (U)",
          "瞻博硬件手册标题包含MX40。MX40 router: Allows usage of the front MIC slots and ports 0 and 1 of the built-in 10-Gigabit Ethernet MIC。The routers are compact and two rack units (U) tall。机箱高度只放进规格正文，空的rack_units没有补。MIC插槽不是固定口。功耗表是MX5、MX10、MX40和MX80共用配置，没有抄到MX40。没有并进MX10，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。",
          [port("ports 0 and 1 of the built-in 10-Gigabit Ethernet MIC"), tall("two rack units (U)")], "Juniper", "network/juniper-mx5-mx10-mx40-mx80.pdf"),
    review("NET-12125", "MX480", JN, "https://www.juniper.net/documentation/us/en/hardware/mx480/mx480.pdf",
           "瞻博硬件手册标题正好是MX480，写The MX480 router is eight rack units (U) tall。英文彩页系统容量7.5 Tbps，中文彩页系统容量9 Tbps。两份官网文档同一栏对不上，整条待核，机箱高度没有写入。MPC和DPC插槽不是固定口。没有并进MX204、MX304或MX40，也没有抄已有规格的MX10003、MX10004、MX10008、MX150、MX240、MX5、MX80或MX960。"),
    miss("NET-12147", "PTX3000BASE", JN, "https://www.juniper.net/documentation/us/en/hardware/ptx3000/ptx3000.pdf",
         "瞻博彩页订货行正好是PTX3000BASE，但22 U写在标题PTX3000的硬件手册上，没有抄到PTX3000BASE。线卡插槽不是固定口。没有并进PTX5000BASE2，也没有抄已有规格的其他PTX。"),
    miss("NET-12148", "PTX5000BASE2", JN, "https://www.juniper.net/documentation/us/en/hardware/ptx5000/topics/topic-map/ptx5000-chassis.html",
         "瞻博彩页订货行正好是PTX5000BASE2。机箱页写PTX5000高62.5 in，没有写U。系统概述写PTX5000 occupies 36 rack units，现场页又写approximately 35.7 U，而且标题是PTX5000，没有抄到PTX5000BASE2。线卡插槽不是固定口。没有并进PTX3000BASE，也没有抄已有规格的其他PTX。"),
    review("NET-12249", "QFX5700", JN, "https://www.juniper.net/us/en/products/switches/qfx-series/qfx5700-ethernet-switches/specs.html",
           "瞻博规格页标题是QFX5700/QFX5700E，写Maximum power draw: 3338 W、Typical power draw: 2722 W。彩页和硬件手册按配置写典型751 W、1259 W、1095 W，最大1622 W、2271 W、1762 W。两份官网文档同一栏功耗对不上，整条待核，口数、功耗和机箱高度没有写入。32 ports of 400GbE是配置选项，不是机箱固定口。没有并进已有规格的其他QFX。"),
    miss("NET-12250", "T1600", JN, "https://www.juniper.net/documentation/product/us/en/t1600/",
         "瞻博T1600文档页这次打开的硬件手册地址返回的是网页，正文没有抽出。第三方转载页不能当官网。没有并进T4000。FPC和PIC插槽不是固定口。"),
    exact("NET-12251", "T4000", JN, "https://networkingdocs.hpe.com/documentation/en_US/release-independent/downloads/t-series/t-series-doc-archives.zip",
          "approximately 21.4 U",
          "瞻博T系列归档里的硬件手册标题正好是T4000 Core Router Hardware Guide。The chassis height of 37.45 in. (95.1 cm) is approximately 21.4 U。机箱高度只放进规格正文，空的rack_units没有补。FPC和PIC插槽不是固定口。电源额定输出不是整机功耗。没有并进T1600。",
          [tall("approximately 21.4 U")], "Juniper", "network/juniper-t4000.pdf"),
    miss("NET-12252", "WLA371", JN, EOL,
         "瞻博停产表把WLA371列在一行共用描述里，型号被拆成多段，没有单独一行正好是WLA371的固定口。没有把共用描述抄到WLA371。没有并进WLA422、WLA432、WLA522、WLA522-WW或WLA632。"),
    miss("NET-12253", "WLA422", JN, EOL,
         "瞻博停产表这次没有打开单独一行正好是WLA422的固定口。共用描述没有抄到WLA422。没有并进WLA371、WLA432、WLA522、WLA522-WW或WLA632。"),
    exact("NET-12254", "WLA432", JN, EOL,
          "dual 1000Base-T 802.3af PoE Ethernet ports",
          "瞻博停产表型号行正好是WLA432。Model Description写dual 1000Base-T 802.3af PoE Ethernet ports。页面没有写U或RU，没有补机架高度。没有并进WLA371、WLA422、WLA522、WLA522-WW或WLA632。",
          [port("dual 1000Base-T 802.3af PoE Ethernet ports")], "Juniper", "network/juniper-eol-q42017.pdf"),
    exact("NET-12255", "WLA522", JN, EOL,
          "single 1000Base-T 802.3af PoE Ethernet port",
          "瞻博停产表型号行正好是WLA522。Model Description写single 1000Base-T 802.3af PoE Ethernet port。页面没有写U或RU，没有补机架高度。没有并进WLA522-WW，也没有把WLA522的口数抄到WLA522-WW。没有并进WLA371、WLA422、WLA432或WLA632。",
          [port("single 1000Base-T 802.3af PoE Ethernet port")], "Juniper", "network/juniper-eol-q42017.pdf"),
    miss("NET-12256", "WLA522-WW", JN, EOL,
         "瞻博停产表只把WLA522-WW写成WLA522的替换型号，没有单独一行正好是WLA522-WW的固定口。-WW没有去掉，也没有把WLA522的口数抄过来。没有并进WLA371、WLA422、WLA432、WLA522或WLA632。"),
    exact("NET-12257", "WLA632", JN, EOL,
          "1000Base-T Ethernet",
          "瞻博停产表型号行正好是WLA632。Model Description写1000Base-T Ethernet。页面没有写U或RU，没有补机架高度。室外电源模块不是整机功耗。没有并进WLA371、WLA422、WLA432、WLA522或WLA522-WW。",
          [port("1000Base-T Ethernet")], "Juniper", "network/juniper-eol-q42017.pdf"),
    miss("NET-12258", "WLC2", JN, EOL,
         "瞻博这次没有打开标题正好是WLC2的规格列或停产型号行。没有并进WLC200、WLC200R、WLC2800、WLC8、WLC800、WLC800R或WLC880R。"),
    miss("NET-12259", "WLC200", JN, EOL,
         "瞻博停产表把WLC200写在WLC200R行的Product列，型号行本身是WLC200R。没有把WLC200R的口数抄到WLC200。没有并进WLC2、WLC200R、WLC2800、WLC8、WLC800、WLC800R或WLC880R。"),
    exact("NET-12260", "WLC200R", JN, EOL,
          "2 x GigE (SFP)",
          "瞻博停产表型号行正好是WLC200R。Model Description写2 x GigE (SFP) and 1 x 10/100Base-T mgmt. ports。管理口不是固定业务口，没有写入。页面没有写U或RU，没有补机架高度。R没有去掉。没有并进WLC2、WLC200、WLC2800、WLC8、WLC800、WLC800R或WLC880R。",
          [port("2 x GigE (SFP)")], "Juniper", "network/juniper-eol-q42017.pdf"),
    miss("NET-12261", "WLC2800", JN, zol("WLC2800"),
         "瞻博案例只点名WLC2800，没有写固定口。没有并进WLC2、WLC200、WLC200R、WLC8、WLC800、WLC800R或WLC880R。"),
    miss("NET-12262", "WLC8", JN, zol("WLC8"),
         "瞻博这次没有打开标题正好是WLC8的规格列或停产型号行。没有并进WLC2、WLC200、WLC200R、WLC2800、WLC800、WLC800R或WLC880R。"),
    miss("NET-12263", "WLC800", JN, zol("WLC800"),
         "瞻博这次没有打开标题正好是WLC800的规格列或停产型号行。没有并进WLC800R或WLC880R，R没有去掉。"),
    miss("NET-12264", "WLC800R", JN, zol("WLC800R"),
         "瞻博案例只点名WLC800R，没有写固定口。R没有去掉。没有并进WLC800或WLC880R。"),
    exact("NET-12265", "WLC880R", JN, EOL,
          "4 x GigE (SFP) and 4 x 1000Base-T ports",
          "瞻博停产表替换型号正好是WLC880R。Replacement Model Description写4 x GigE (SFP) and 4 x 1000Base-T ports。页面没有写U或RU，没有补机架高度。R没有去掉。没有并进WLC2、WLC200、WLC200R、WLC2800、WLC8、WLC800或WLC800R。",
          [port("4 x GigE (SFP) and 4 x 1000Base-T ports")], "Juniper", "network/juniper-eol-q42017.pdf"),
    review("NET-12268", "NC5200C", GW, "https://fr.genew.com/Genew-Enterprise-IPPBX-NuBiz%E2%84%A2-NC5200C-pd43598772.html",
           "震有官网法语、西语和日语页标题都有NC5200C，写4U、176 ports FXS、4 ports E1 / 16 T1、消费150W。4 ports E1 / 16 T1是两种容量，页面又写可插接口模块。同一栏口数不是一组固定口，整条待核，口数、功耗和机箱高度没有写入。FE端口镜像不是口数。没有把系列页NC5200D+、NC5200E+或NC5200P的以太网口数抄过来。"),
    third("NET-12269", "ZBT-WE1826", ZB, "https://detail.zol.com.cn/wireless_router/index1143366.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "智博通官网这次没有打开标题正好是ZBT-WE1826的产品页。中关村产品页标题正好是ZBT ZBT-WE1826，参数页口数相同，都写1个10/100Mbps WAN口，4个10/100Mbps LAN口。USB不是固定口。页面没有写U或RU，没有补机架高度。没有并进ZBT-WG3526。三方，低置信。",
          [port("1个10/100Mbps WAN口，4个10/100Mbps LAN口")], "中关村在线"),
    third("NET-12270", "ZBT-WG3526", ZB, "https://detail.zol.com.cn/wireless_router/index1143371.shtml",
          "1个10/100Mbps WAN口，4个10/100Mbps LAN口",
          "智博通官网产品标题写成WG3526，不是库内整串ZBT-WG3526，没有互并，也没有把官网千兆口抄过来。中关村产品页和参数页标题都有ZBT-WG3526，都写1个10/100Mbps WAN口，4个10/100Mbps LAN口。USB不是固定口。页面没有写U或RU，没有补机架高度。没有并进ZBT-WE1826。三方，低置信。",
          [port("1个10/100Mbps WAN口，4个10/100Mbps LAN口")], "中关村在线"),
    miss("NET-12272", "NTC4482", ZC, zol("NTC4482"),
         "中创信测官网这次没有打开标题正好是NTC4482的规格页。高校询价只点名型号，没有写固定口。没有并进7048L。"),
    miss("NET-12273", "7048L", ZC, zol("7048L"),
         "中创信测这次没有打开标题正好是7048L的规格页。没有并进NTC4482。"),
    miss("NET-12274", "PT9250", CT, zol("PT9250"),
         "中国电信官网这次没有打开标题正好是PT9250的规格页。没有并进TEWA-766G。"),
    miss("NET-12275", "TEWA-766G", CT, zol("TEWA-766G"),
         "中国电信官网这次没有打开标题正好是TEWA-766G的规格页。京东标题写成电信光猫天邑766，不是库内整串，没有互并。没有并进PT9250。"),
    third("NET-12277", "AC-V3100", NP, "https://detail.zol.com.cn/wireless_controller/index1233204.shtml",
          "4个10/100/1000M以太网口",
          "中科网威官网这次没有打开标题正好是AC-V3100的规格页。中关村产品页和参数页标题正好是中科网威AC-V3100，都写4个10/100/1000M以太网口。Console和USB不是固定口。页面没有写U或RU，没有补机架高度。没有并进已有规格的AC-V3600或AC-3200。三方，低置信。",
          [port("4个10/100/1000M以太网口")], "中关村在线"),
    exact("NET-12279", "AP-V120P", NP, "https://anysec.com/products/wuxian.html",
          "1×100M 上行 + 2×100M 下行",
          "中科网威官网型号表这一行正好是AP-V120P。上联接口写1×100M 上行 + 2×100M 下行。无线速率300 Mbps不是网口。页面没有写U或RU，没有补机架高度。系列手册没有列出AP-V120P，没有从手册抄口数。没有并进已有规格的AP-V200、AP-V220、AP-V230或AP-V302。",
          [port("1×100M 上行 + 2×100M 下行")], "Anysec"),
    miss("NET-12301", "MSG9000", ZT, zol("MSG9000"),
         "中兴官网这次没有打开标题正好是MSG9000的规格页。京东打开的是华三MSG360，不是这一款。"),
    miss("NET-12373", "ZXSEC US350", ZT, zol("ZXSEC US350"),
         "中兴官网这次没有打开标题正好是ZXSEC US350的规格页。没有并进ZXSEC US515或ZXSEC US70。"),
    miss("NET-12374", "ZXSEC US515", ZT, "https://product.pconline.com.cn/switch/zte/479534_price.html",
         "中兴官网这次没有打开标题正好是ZXSEC US515的规格页。太平洋只打开报价页，不是参数页，没有按报价页写入。没有并进ZXSEC US350或ZXSEC US70。"),
    miss("NET-12375", "ZXSEC US70", ZT, zol("ZXSEC US70"),
         "中兴官网这次没有打开标题正好是ZXSEC US70的规格页。太平洋列表只写二层和支持网管，没有写固定口。没有并进ZXSEC US350或ZXSEC US515。"),
    miss("NET-12428", "ZXR10 T160G", ZT, zol("ZXR10 T160G"),
         "中兴官网这次没有打开标题正好是ZXR10 T160G的规格页。没有并进ZXR10 T40G或ZXR10 T64G。"),
    miss("NET-12429", "ZXR10 T40G", ZT, zol("ZXR10 T40G"),
         "中兴官网这次没有打开标题正好是ZXR10 T40G的规格页。没有并进ZXR10 T160G或ZXR10 T64G。"),
    miss("NET-12430", "ZXR10 T64G", ZT, zol("ZXR10 T64G"),
         "中兴官网这次没有打开标题正好是ZXR10 T64G的规格页。太平洋列表只写参考价，不是参数页。没有并进ZXR10 T160G或ZXR10 T40G。"),
    miss("NET-12732", "RS-8902-AC", ZT, zol("RS-8902-AC"),
         "中兴官网这次没有打开标题正好是RS-8902-AC的规格页。没有并进已有规格的RS-6902-CHS、RS-6905-CHS-AC、RS-6908-CHS-AC或ZXR10 6902。"),
]


def check_lists() -> None:
    counts: dict[str, int] = {}
    seen, urls = [], {}
    for row in ROWS:
        counts[row["disposition"]] = counts.get(row["disposition"], 0) + 1
        seen.append(row["standard_id"])
        urls[row["url"]] = urls.get(row["url"], 0) + 1
        blob = row["basis"] + (row.get("summary") or "") + " ".join(value for _, _, value in row["fields"])
        if "电源功率没有写" in blob:
            raise RuntimeError(row["standard_id"])
        if row["disposition"] not in {"完全匹配", "三方"} and row["fields"]:
            raise RuntimeError(row["standard_id"])
    if len(ROWS) != 50 or len(seen) != len(set(seen)):
        raise RuntimeError((len(ROWS), len(set(seen))))
    if counts != {"完全匹配": 13, "仍未找到": 29, "待核": 5, "三方": 3}:
        raise RuntimeError(counts)
    if sum(len(row["fields"]) for row in ROWS) != 20:
        raise RuntimeError(sum(len(row["fields"]) for row in ROWS))
    if any(count >= 30 for count in urls.values()):
        raise RuntimeError(max(urls, key=urls.get))


def dump_database() -> None:
    dest = ROOT / "backups" / f"device_inventory_ai_quote_test_before_spec_backfill_{datetime.now():%Y%m%d_%H%M%S}.dump"
    dest.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password
    subprocess.run(
        ["pg_dump", "-Fc", "-h", engine.url.host or "localhost", "-p", str(engine.url.port or 5432),
         "-U", engine.url.username or "device_inventory_user",
         "-d", engine.url.database or "device_inventory_ai_quote_test", "-f", str(dest)],
        check=True, env=env,
    )
    print("backup", dest)


def one(db: Session, standard_id: str) -> NetworkDevice:
    return db.query(NetworkDevice).filter(NetworkDevice.standard_id == standard_id).one()


def device_snapshot(item: NetworkDevice) -> tuple:
    return (
        item.model, item.alias, item.spec_product_id, item.spec_summary, item.spec_match_method,
        item.source_level, item.source_url, item.evidence_file, item.original_price, item.template_id,
        item.rack_units, item.switching_cap_gbps, item.downlink_ports, item.uplink_ports,
        item.is_archived, item.archive_reason, item.manufacturer,
    )


def unmapped(db: Session) -> int:
    return db.execute(text(
        "SELECT count(*) FROM network_device WHERE spec_product_id IS NULL AND is_archived IS NOT TRUE"
    )).scalar()


def field_snapshot(db: Session) -> dict:
    state = {}
    for spec_id in KEEP_FIELDS:
        rows = db.query(DeviceSpecField).filter(DeviceSpecField.product_id == spec_id).order_by(DeviceSpecField.sort_order).all()
        state[spec_id] = tuple((row.field_name, row.field_value) for row in rows)
    return state


def apply(db: Session) -> list[int]:
    check_lists()
    if db.query(DeviceSpecProduct.id).order_by(DeviceSpecProduct.id.desc()).first()[0] != 47763:
        raise RuntimeError("spec id")
    if db.get(DeviceSpecProduct, 47763).model != "DWL-2100AP":
        raise RuntimeError("47763")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    frozen = {}
    for spec_id in FROZEN:
        product = db.get(DeviceSpecProduct, spec_id)
        if product is None:
            raise RuntimeError(spec_id)
        frozen[spec_id] = (product.model, product.remark)
    for standard_id in HELD + NE:
        if one(db, standard_id).spec_product_id:
            raise RuntimeError(standard_id)
    if unmapped(db) != 5711:
        raise RuntimeError(unmapped(db))
    sequence = db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one()
    if sequence != (47763, True):
        raise RuntimeError(sequence)
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        expected_rack = SKIP_RACK.get(standard_id)
        if item.spec_product_id != spec_id or item.rack_units != expected_rack:
            raise RuntimeError((standard_id, item.spec_product_id, item.rack_units))
    before = {row.standard_id: device_snapshot(row) for row in db.query(NetworkDevice).all()}
    kept_fields = field_snapshot(db)
    if kept_fields[47763] != (("端口", "10/100BASE-TX port for connection to Ethernet or DSL/cable modem"), ("设备功耗", "5 watts (max.)")):
        raise RuntimeError(kept_fields[47763])
    if kept_fields[47757][0][0] != "端口" or ("机箱高度", "2 U") not in kept_fields[47757]:
        raise RuntimeError(kept_fields[47757])
    if kept_fields[47758][0][0] != "端口" or ("机箱高度", "2 U") not in kept_fields[47758]:
        raise RuntimeError(kept_fields[47758])
    if kept_fields[47744] != (("端口", "(1) RJ-45, 10Base-T"),):
        raise RuntimeError(kept_fields[47744])
    if kept_fields[47657] != (("端口", "24 10/100/1000BASE-T，2 combo SFP"), ("设备功耗", "31.2W"), ("机箱高度", "1U")):
        raise RuntimeError(kept_fields[47657])
    if kept_fields[47698] != (("端口", "Auto MDI/MDIX WAN port，four LAN ports"),):
        raise RuntimeError(kept_fields[47698])
    if kept_fields[47355] != (("机箱高度", "38RU"),):
        raise RuntimeError(kept_fields[47355])
    rack_before = {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()}
    for row in ROWS:
        item = one(db, row["standard_id"])
        if item.model != row["model"] or item.manufacturer != row["brand"] or item.spec_product_id or item.is_archived:
            raise RuntimeError((row["standard_id"], item.model, item.manufacturer))
        if item.rack_units is not None:
            raise RuntimeError((row["standard_id"], item.rack_units))
    dump_database()
    new_ids = []
    for row in ROWS:
        if not row["fields"]:
            continue
        item = one(db, row["standard_id"])
        spec = DeviceSpecProduct(
            batch=BATCH, manufacturer=item.manufacturer, series=item.series, model=item.model,
            device_category="网络", collection_result="已提取", field_count=len(row["fields"]),
            site=row["site"], page_url=row["url"], collect_date="2026-12-18",
            channel_type=row["channel"], channel_note=row["note"], remark=row["basis"], pdf_filename=row["pdf"],
        )
        db.add(spec)
        db.flush()
        new_ids.append(spec.id)
        for index, (section, name, value) in enumerate(row["fields"]):
            db.add(DeviceSpecField(product_id=spec.id, section=section, field_name=name, field_value=value, sort_order=index))
        item.spec_product_id = spec.id
        item.spec_match_method = row["method"]
        item.source_level = row["level"]
        item.source_url = row["url"]
        item.evidence_file = row["pdf"]
        item.spec_summary = row["summary"]
        item.switching_cap_gbps = None
        item.downlink_ports = None
        item.uplink_ports = None
    db.flush()
    if new_ids != list(range(47764, 47780)):
        raise RuntimeError(new_ids)
    expected = {}
    cursor = 47764
    for row in ROWS:
        if row["fields"]:
            expected[row["standard_id"]] = cursor
            cursor += 1
    for row in ROWS:
        item = one(db, row["standard_id"])
        old = before[row["standard_id"]]
        if item.model != old[0] or item.alias != old[1] or item.original_price != old[8] or item.template_id != old[9] or item.rack_units != old[10]:
            raise RuntimeError(row["standard_id"])
        if item.downlink_ports or item.uplink_ports or item.switching_cap_gbps or item.is_archived:
            raise RuntimeError(row["standard_id"])
        if row["fields"]:
            if item.spec_product_id != expected[row["standard_id"]] or item.spec_summary != row["summary"] or item.rack_units is not None:
                raise RuntimeError(row["standard_id"])
        elif item.spec_product_id or item.spec_summary != old[3]:
            raise RuntimeError(row["standard_id"])
    written = set(expected)
    for standard_id, snapshot in before.items():
        if standard_id in written:
            continue
        if device_snapshot(one(db, standard_id)) != snapshot:
            raise RuntimeError(standard_id)
    for spec_id, snapshot in frozen.items():
        product = db.get(DeviceSpecProduct, spec_id)
        if (product.model, product.remark) != snapshot:
            raise RuntimeError(spec_id)
    if field_snapshot(db) != kept_fields:
        raise RuntimeError("kept fields")
    if {row.standard_id: row.rack_units for row in db.query(NetworkDevice).all()} != rack_before:
        raise RuntimeError("racks")
    for spec_id in GAPS:
        if db.get(DeviceSpecProduct, spec_id) is not None:
            raise RuntimeError(spec_id)
    if unmapped(db) != 5695:
        raise RuntimeError(unmapped(db))
    if db.execute(text("SELECT last_value, is_called FROM device_spec_product_id_seq")).one() != (47779, True):
        raise RuntimeError("sequence")
    for standard_id, spec_id in SKIP.items():
        item = one(db, standard_id)
        if item.spec_product_id != spec_id or item.rack_units != SKIP_RACK.get(standard_id):
            raise RuntimeError(standard_id)
    db.commit()
    return new_ids


def _put(ws, row_index: int, col: int, value) -> None:
    cell = ws.cell(row_index, col)
    cell.value = value
    cell.font = FONT
    cell.alignment = WRAP


def last_filled(ws) -> int:
    row = ws.max_row
    while row > 1 and not ws.cell(row, 2).value:
        row -= 1
    return row


def update_excel() -> None:
    check_lists()
    wb = load_workbook(EXCEL)
    detail, params, pending, third_sheet, alias = wb["明细"], wb["参数明细"], wb["待核"], wb["三方来源"], wb["并入别名"]
    if detail.cell(7468, 2).value != "NET-12106" or detail.cell(7468, 4).value != "M7I" or detail.cell(START, 2).value:
        raise SystemExit("明细边界不对")
    if last_filled(pending) != 571 or pending.cell(571, 2).value != "NET-12106" or last_filled(third_sheet) != 711 or third_sheet.cell(711, 2).value != "NET-11869" or alias.max_row != 40 or last_filled(params) != 9873:
        raise SystemExit(f"附表边界不对 {last_filled(pending)} {last_filled(params)}")
    if params.cell(9873, 2).value != "NET-11856":
        raise SystemExit("param tail")
    kept = {row_index: [detail.cell(row_index, col).value for col in range(1, 17)] for row_index in (7468,)}
    existing = {detail.cell(row, 2).value for row in range(2, START)}
    param_row = last_filled(params)
    pending_row = last_filled(pending)
    third_row = last_filled(third_sheet)
    for offset, row in enumerate(ROWS):
        if row["standard_id"] in existing:
            raise SystemExit(row["standard_id"])
        written = bool(row["fields"])
        values = [
            "网络", row["standard_id"], row["brand"], row["model"], row["disposition"], row["model"], None,
            row["url"], row.get("pdf"), len(row["fields"]) if written else 0, row.get("summary"), row["basis"],
            row.get("confidence"), row.get("source_kind"), row.get("source_name"),
            None if written else row["basis"],
        ]
        for col, value in enumerate(values, 1):
            _put(detail, START + offset, col, value)
        if written:
            for section, name, value in row["fields"]:
                param_row += 1
                for col, cell in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["disposition"], section, name, value], 1):
                    _put(params, param_row, col, cell)
            if row["disposition"] == "三方":
                third_row += 1
                for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["source_name"], row["url"], "低", row["basis"]], 1):
                    _put(third_sheet, third_row, col, value)
        if row["disposition"] == "待核":
            pending_row += 1
            for col, value in enumerate(["网络", row["standard_id"], row["brand"], row["model"], row["url"], row["basis"]], 1):
                _put(pending, pending_row, col, value)
    for row_index, old in kept.items():
        if [detail.cell(row_index, col).value for col in range(1, 17)] != old:
            raise SystemExit(f"已有行被改 {row_index}")
    if detail.cell(7468, 2).value != "NET-12106" or detail.cell(7469, 2).value != "NET-12107" or detail.cell(7518, 2).value != "NET-12732" or detail.cell(7519, 2).value:
        raise SystemExit("追加不对")
    if last_filled(pending) != 576 or pending.cell(572, 2).value != "NET-12112" or pending.cell(574, 2).value != "NET-12125" or pending.cell(576, 2).value != "NET-12268":
        raise SystemExit(f"pending {last_filled(pending)}")
    if last_filled(params) != 9893 or params.cell(9874, 2).value != "NET-12116" or params.cell(9893, 2).value != "NET-12279":
        raise SystemExit(f"params {last_filled(params)} {params.cell(last_filled(params), 2).value}")
    if last_filled(third_sheet) != 714 or third_sheet.cell(712, 2).value != "NET-12269" or third_sheet.cell(714, 2).value != "NET-12277" or alias.max_row != 40:
        raise SystemExit("third")
    detail.auto_filter.ref = "A1:P7518"
    params.auto_filter.ref = "A1:H9893"
    pending.auto_filter.ref = "A1:F576"
    third_sheet.auto_filter.ref = "A1:H714"
    summary = wb["汇总"]
    cell = summary.cell(summary.max_row + 2, 1, "这 50 条：完全匹配 13，系列级参数 0，三方 3，仍未找到 29，待核 5，并入别名 0。口数只抄标题正好是这一款的那一栏。后缀和已有规格没有互并，已有机架高度没有改。")
    cell.font = FONT
    cell.alignment = WRAP
    wb.save(EXCEL)
    print("counts", 13, 0, 3, 29, 5, 0)


def main() -> None:
    check_lists()
    db = SessionLocal()
    try:
        new_ids = apply(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    update_excel()
    print("specs", new_ids[0], new_ids[-1])


if __name__ == "__main__":
    main()
