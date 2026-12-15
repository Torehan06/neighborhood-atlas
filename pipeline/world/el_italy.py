"""Italy: Milan, official results by sezione elettorale from the Comune di Milano open-data portal (dati.comune.milano.it).

  Camera dei Deputati 2022   list votes per sezione (Voti di lista, lists in the uninominal college; the Comune's "dati ufficiosi")
  European Parliament 2024   list votes per sezione
  Mayor 2021 (first round)   candidate votes per sezione

The Comune publishes no sezione outlines, only the stradario (every civico of the city and the sezione its residents vote in,
one file per election) and the civici with coordinates. So each sezione becomes the set of address points it serves: a civico is
placed at its coordinates (civici file; sub-units of one building are averaged, a civico that has since changed number falls back
to the average of its street), projected to EPSG:32632, and assigned to the NIL that contains it (nearest NIL within 300 m).
A sezione's electors and votes are spread over NILs in proportion to its civici in each NIL, i.e. by address count, which stands
in for the area its residents occupy. Sezioni with no address in the stradario (hospitals, prisons, special sections) are left out
and counted. Shares are of list (or candidate) votes; turnout is votanti / elettori.
"""
import csv
from collections import defaultdict
from wcommon import ROOT, get

RAW = ROOT / "data" / "raw" / "world" / "it_votes"
A = {"User-Agent": "neighborhood-atlas data pipeline"}
D = "https://dati.comune.milano.it/dataset/"
SRC = {
    "pol22_liste.csv": D + "7393762b-4a64-4153-bc21-067b4295ab9a/resource/77aabef9-08cd-42b9-a147-3437ebc37f43/download/ds1990_camera_20220925_voti_liste.csv",
    "pol22_riep.csv": D + "64a53c5e-5deb-4d39-af73-8bac75c4e6eb/resource/2dda3feb-679e-4e7b-9fd6-079e26d3046a/download/ds1986_camera_20220925_riepilogo_liste.csv",
    "eu24_liste.csv": D + "9f71a711-9bb7-40cf-aa57-398d68b55685/resource/8fb11a94-3ddc-453c-9a10-10c2efd70b4f/download/ds2747_europee_20240608_voti_liste.csv",
    "eu24_riep.csv": D + "4b0760fc-ecea-425c-bcf5-8cf0ecea5257/resource/0184f5ff-6120-4002-9f9d-d27c210bbb5b/download/ds2746_europee_20240608_riepilogo_sezioni.csv",
    "com21_liste.csv": D + "bef46f26-8821-47ad-892f-f116fd43874a/resource/115a9ec5-6ea7-431d-a454-2282afae19a5/download/ds1628_elezioni-comunali-2021-sindaco-voti-di-lista-per-sezione.csv",
    "com21_riep.csv": D + "3434dda5-0b83-43f9-94fb-5667752869b9/resource/4e79ffd5-ed08-4bbe-8aae-fa3009c84e01/download/ds1624_elezioni-comunali-2021-sindaco-riepiloghi-di-sezione.csv",
    "reg23_liste.csv": D + "ac416768-0189-4837-9b40-e1f535940268/resource/035fb5eb-b46f-4e7e-8df5-31ed3c914b83/download/ds2207_regionali_20230212_voti_liste.csv",
    "reg23_riep.csv": D + "c621911e-588b-430a-96a4-595ffd4924d4/resource/0c2ffbf0-ab3d-48f8-8f56-1b7bacc63204/download/ds2205_regionali_20230212_riepilogo_liste.csv",
    "pol92_l.zip": D + "d15e95a7-b03d-4b15-8340-bee483198067/resource/9ace640e-dcff-471d-94ea-e83c0f440075/download/ds1135_elezioni_liste_19920405_voti_e2.zip",
    "pol92_t.zip": D + "f0a8d686-d38e-48de-b00e-d3347e8f182e/resource/6b79bb9a-93f4-46e4-b598-f30f744ad401/download/ds1207_elezioni_total_19920405_voti_e2.zip",
    "eu94_l.zip": D + "78354238-0385-4db0-a434-00d55d786f9f/resource/714f77e3-d873-4483-8d0e-295c5b3ec4ba/download/ds1141_elezioni_liste_19940612_voti_e1.zip",
    "eu94_t.zip": D + "b0feffa7-b365-4659-895d-3fb773866b4a/resource/901a8f72-7ed7-4705-8853-d32bc195c368/download/ds1213_elezioni_total_19940612_voti_e1.zip",
    "eu99_l.zip": D + "6f097898-a529-4c48-8d7f-e98f4529a35e/resource/de987666-ae0d-43e0-bc76-6d786761ad81/download/ds1150_elezioni_liste_19990613_voti_e1.zip",
    "eu99_t.zip": D + "ee33d922-dbb5-41e9-9cfd-2a9c26137523/resource/e20f5972-fb6f-4447-ae11-8e4f1ecea044/download/ds1222_elezioni_total_19990613_voti_e1.zip",
    "ref01.csv": D + "6c55df51-7dd8-4f9d-975f-d657b12cc5e4/resource/3bbfe629-0f4d-4880-850f-4f4dff7925fc/download/ds1411_20011007_voti_e1.csv",
    "eu04_l.zip": D + "9d200831-9e59-4670-b861-09767c353787/resource/d0da12fb-451f-40a5-a6aa-a867b9087e71/download/ds1158_elezioni_liste_20040612_voti_e1.zip",
    "eu04_t.zip": D + "b8125bde-c4e3-4595-99fa-ccf1d561bcae/resource/ce9e174d-ca5a-4a38-a2a8-151db17d4a4c/download/ds1230_elezioni_total_20040612_voti_e1.zip",
    "pol06_l.zip": D + "88202686-5881-4ec5-a4ff-74951d079625/resource/f9d9ba2b-596c-47c8-a717-210d4b9e0f8f/download/ds1162_elezioni_liste_20060409_voti_e2.zip",
    "pol06_t.zip": D + "49f77c82-7cf3-47b1-a2f2-8c602117e0c7/resource/6993de37-bdd7-42d0-8e9a-b2cc579230d3/download/ds1234_elezioni_total_20060409_voti_e2.zip",
    "pol08_l.zip": D + "3dca3e50-c99d-4188-8f0e-7b20fbf8551f/resource/409eb9a5-df3f-4cae-ab91-e6676161be9d/download/ds1166_elezioni_liste_20080413_voti_e2.zip",
    "pol08_t.zip": D + "0391a6a4-f581-40bf-896c-f97201a576b9/resource/c21a0bb1-fa81-4704-a569-3c036592aeea/download/ds1238_elezioni_total_20080413_voti_e2.zip",
    "eu09_l.zip": D + "23fb84a9-e648-4e40-84df-96967c28572e/resource/a26e0f28-d5c0-4bf1-aee0-6b836ab79a2a/download/ds1167_elezioni_liste_20090606_voti_e1.zip",
    "eu09_t.zip": D + "0df23601-09ce-4874-af81-a20f451e72b2/resource/951c0dc5-ec47-4c06-ae91-149913dc4f4f/download/ds1239_elezioni_total_20090606_voti_e1.zip",
    "com11_l.zip": D + "f39b9e35-d31d-4c61-8d2f-cd04d30e628d/resource/e74fe9c7-3fa4-493f-8be6-a290342d95fc/download/ds1173_elezioni_liste_20110515_voti_e1.zip",
    "com11_t.zip": D + "ab3cab82-5530-4f1d-ac1d-d0e99f8be783/resource/60197b61-8078-4017-af94-4e3df02a93dd/download/ds1245_elezioni_total_20110515_voti_e1.zip",
    "ref11.csv": D + "6b746fa3-b0ed-42a2-9ebd-37e1312f5775/resource/aa8e9ad3-0e9f-45df-a4d0-609e247176b3/download/ds1422_20110612_voti_e11.csv",
    "pol13_l.zip": D + "b05b37c3-c71c-4438-9d34-37885ea8e7d0/resource/2bcd075a-0c0c-43c5-b32d-0aaebcc5153f/download/ds1179_elezioni_liste_20130224_voti_e2.zip",
    "pol13_t.zip": D + "4fbdc091-83cc-4b1b-b5ea-e74fa658b148/resource/45cdcafa-2cd6-4cad-b01a-07710c4a6d26/download/ds1251_elezioni_total_20130224_voti_e2.zip",
    "eu14_l.zip": D + "83e87d74-d542-48f2-8b03-906c547b06a1/resource/6b521dc4-bc64-4baa-bec1-9417697f40c4/download/ds1182_elezioni_liste_20140525_voti_e1.zip",
    "eu14_t.zip": D + "decbe508-9f5f-44fb-9868-aa960e2ffe91/resource/bbd1d401-add5-4298-8a48-c01908193c53/download/ds1254_elezioni_total_20140525_voti_e1.zip",
    "com16_l.zip": D + "8c1c4a59-c65f-48af-b3c4-a4606531c25d/resource/1367cb41-7417-438d-ba7d-cbad2e918c73/download/ds1183_elezioni_liste_20160605_voti_e1.zip",
    "com16_t.zip": D + "5cac0638-458e-457d-a46a-23c4bf5a0893/resource/6a47cbf2-959d-4a5d-95e9-a937cf71cbad/download/ds1255_elezioni_total_20160605_voti_e1.zip",
    "ref16.csv": D + "eb9a61c3-3339-45cc-a3ae-4762478ba673/resource/69585fa8-872b-465e-9014-97cec0338579/download/ds1370_20161204_voti_e1.csv",
    "pol18_l.zip": D + "ce70ab5d-5b76-49eb-a8b3-5e267b556044/resource/f41293bd-90c5-4d84-89bb-f883ab48d6ae/download/ds1191_elezioni_liste_20180304_voti_e4.zip",
    "pol18_t.zip": D + "d9556bb7-87f9-45cc-9945-833fc6ab0953/resource/23177796-692d-4e05-877d-61b16f9b8840/download/ds1263_elezioni_total_20180304_voti_e4.zip",
    "reg18_l.zip": D + "6eaf1f60-d0cc-4c40-959a-10a07c55f941/resource/ff6d85a7-4d16-473d-864f-46d320bacd85/download/ds1192_elezioni_liste_20180304_voti_e5.zip",
    "reg18_t.zip": D + "d2f6ac37-3e4a-451f-a466-5316896200c7/resource/37cea678-843f-4200-a2ac-ea8f25adf74f/download/ds1264_elezioni_total_20180304_voti_e5.zip",
    "eu19_l.zip": D + "7f613415-4979-433e-bb67-5100f1267ed8/resource/bed11c92-6a08-4dc2-901a-b8b0423d7386/download/ds1194_elezioni_liste_20190526_voti_e1.zip",
    "eu19_t.zip": D + "8d8dc043-0e44-478f-b13d-e063fc2b645c/resource/30505ec3-1f88-4cb5-aa3e-8ae7c085ec71/download/ds1266_elezioni_total_20190526_voti_e1.zip",
    "ref20.csv": D + "cb5e8136-5d94-49f2-9639-724185efc6a1/resource/a7216820-5c95-404c-94b6-2c5e729db5d0/download/ds1461_20200920_voti_e1.csv",
    "ref25.csv": D + "01410bda-7e30-44ee-85d8-916344886e0f/resource/56319c6d-b328-4873-b377-d893b7c82025/download/ds2934_20250608_voti_e5.csv",
    "str01.zip": D + "e366b289-d72a-4d87-a24c-93c713b13d28/resource/412a15e1-a09b-472d-958c-025bfdf5eb79/download/ds1096_elezioni_20010513_str.zip",
    "str01_oct.zip": D + "9017adc6-690b-42c2-8214-d46ba56bd577/resource/ceb585ba-1eef-48c5-a3ae-8fd0865b828d/download/ds1359_20011007_str.zip",
    "str04.zip": D + "f6e270c5-dfad-4899-a733-3ce4f6caecb0/resource/9cac4f1d-e62e-47bf-9be0-638a47bb2798/download/ds1098_elezioni_20040612_str.zip",
    "str06.zip": D + "120a3f5a-ba45-499f-98cf-acdf127bc529/resource/e48ef2c9-15c3-41bc-8e57-6315dabe47ce/download/ds1102_elezioni_20060409_str.zip",
    "str08.zip": D + "e85dfb8e-0997-48a0-bae3-def3024c8a08/resource/508e0896-9f40-4c9c-893f-1e14e56a7f38/download/ds1106_elezioni_20080413_str.zip",
    "str09.zip": D + "a50e0efa-9a4e-44fc-b0e7-f5ab0fefcc6e/resource/3f5f98d9-c611-40b9-9fe6-63a94e5b5fca/download/ds1108_elezioni_20090606_str.zip",
    "str11.zip": D + "fdedb3f9-cc65-4e28-a456-466266ffbea0/resource/507b43e1-a675-4cea-a11a-7e37b3c8e551/download/ds1112_elezioni_20110515_str.zip",
    "str11_ref.zip": D + "6783ab81-80d9-4c50-9592-79e8887e5f89/resource/504eec5a-6ca8-4098-9ed8-13f8eb5105c2/download/ds1358_20110612_str.zip",
    "str13.zip": D + "61ab7bc4-62e3-428f-ab2a-3e14efbbab05/resource/16213193-9b6a-4e0c-abfb-be3577459b94/download/ds1114_elezioni_20130224_str.zip",
    "str14.zip": D + "a6a98292-5b6a-416f-800f-b77bbfdc0f12/resource/49b78ad8-5fee-498f-b387-778246954dff/download/ds1116_elezioni_20140525_str.zip",
    "str16.zip": D + "0cd86ae8-b107-4337-9090-2e889581495a/resource/7cd804d6-d361-4c4a-aca7-7bc37dbb25dd/download/ds1118_elezioni_20160605_str.zip",
    "str16_ref.zip": D + "984a4d5b-b385-490c-9470-058731da3bfe/resource/737752cf-2a41-4cbd-b160-b581a121a291/download/ds1353_20161204_str.zip",
    "str18.zip": D + "88950d5c-4a1f-4560-b9d6-8e8400def647/resource/389da66c-063f-4bdf-a686-bfe393e80fa3/download/ds1120_elezioni_20180304_str.zip",
    "str19.zip": D + "d332a360-d66f-4064-aa81-141d361bd4ca/resource/da040d31-9418-48c2-befe-88bf550ef9ce/download/ds1122_elezioni_20190526_str.zip",
    "str20.csv": D + "7c68e548-e2d8-4a63-bb18-9184e8507440/resource/7d7b1430-d1a1-4b5c-b0c3-900093da0ddd/download/ds939_stradario_elettorale_2020.csv",
    "str21.csv": D + "dc07700f-5da7-4680-ae50-0b31f8be63a4/resource/7e931d44-5231-4c49-b56e-664d75f40795/download/ds1614_stradario_elettorale_2021.csv",
    "str22.zip": D + "747266d3-2f09-4c3d-8a37-06b7d66a9601/resource/64cffec1-544c-4ba7-a18b-6ca774a273cf/download/ds1979_stradario_elettorale_politiche_2022.zip",
    "str23.csv": D + "dc2ae5a9-54ec-4de6-b532-e68c8d2bd6ea/resource/d1fd680e-b92d-4174-84f6-6eeddfe2da5a/download/stradario_dic2022.csv",
    "str24.csv": D + "ba8b1bc3-377b-4b58-853e-b154ada169f5/resource/71565707-978d-4905-b829-601bbd0af3ed/download/ds2741_stradario_elettorale_apr2024.csv",
    "str25.csv": D + "5f851d62-9a05-4234-8667-f6da2366cb55/resource/34c21572-6675-4851-acab-a7d104b9e3e8/download/ds2922_stradario_referendum_2025.csv",
    "civ.zip": D + "5c6519f6-6d26-41c9-b53b-6106e08d1b90/resource/533b4e63-3d78-4bb5-aeb4-6c5f648f7f21/download/ds634_civici_coordinategeografiche_20261201_final_csv.zip",
}

COL = {"FdI": "#4a6fc9", "PD": "#e2001a", "Lega": "#2fa84f", "M5S": "#f2c80f", "FI": "#5ab4f0", "Azione-IV": "#8a7be0",
       "AVS": "#7fbf4f", "DC / PPI": "#3b82bd", "PSI": "#df3f6f", "Pisapia": "#e2001a", "Moratti": "#4a6fc9",
       "Sala": "#e2001a", "Parisi": "#4a6fc9", "Bernardo": "#4a6fc9", "Yes": "#2e9e4f", "No": "#c0392b", "Other": "#999999"}
PARTIES = ["FdI", "PD", "Lega", "M5S", "FI", "Azione-IV", "AVS"]
PARTY = [("fratelli d'italia", "FdI"), ("alleanza nazionale", "FdI"),
         ("partito democratico", "PD"), ("uniti nell'ulivo", "PD"), ("l'ulivo", "PD"), ("ulivo", "PD"),
         ("democratici di sinistra", "PD"), ("pds", "PD"), ("la margherita", "PD"), ("la rosa nel pugno", "PD"),
         ("lega", "Lega"), ("movimento 5 stelle", "M5S"), ("m5s", "M5S"),
         ("forza italia", "FI"), ("il popolo della libert", "FI"), ("popolo della libert", "FI"),
         ("azione", "Azione-IV"), ("scelta civica", "Azione-IV"),
         ("alleanza verdi e sinistra", "AVS"), ("verdi", "AVS"),
         ("dc", "DC / PPI"), ("ppi", "DC / PPI"), ("psi", "PSI")]
CDX22 = ("FdI", "Lega", "FI", "NM")
ELECTIONS = [
    ("eu99",  "1999 European Parliament", "euro", 1999.45, "eu99_l.zip", "eu99_t.zip", "str01.zip"),
    ("ref01", "2001 Constitutional Title V referendum", "ref", 2001.77, "ref01.csv", None, "str01_oct.zip"),
    ("eu04",  "2004 European Parliament", "euro", 2004.45, "eu04_l.zip", "eu04_t.zip", "str04.zip"),
    ("pol06", "2006 Camera (list votes)", "general", 2006.27, "pol06_l.zip", "pol06_t.zip", "str06.zip"),
    ("pol08", "2008 Camera (list votes)", "general", 2008.28, "pol08_l.zip", "pol08_t.zip", "str08.zip"),
    ("eu09",  "2009 European Parliament", "euro", 2009.43, "eu09_l.zip", "eu09_t.zip", "str09.zip"),
    ("com11", "2011 mayor (first round)", "com", 2011.37, "com11_l.zip", "com11_t.zip", "str11.zip"),
    ("ref11", "2011 Public Water referendum", "ref", 2011.45, "ref11.csv", None, "str11_ref.zip"),
    ("pol13", "2013 Camera (list votes)", "general", 2013.15, "pol13_l.zip", "pol13_t.zip", "str13.zip"),
    ("eu14",  "2014 European Parliament", "euro", 2014.40, "eu14_l.zip", "eu14_t.zip", "str14.zip"),
    ("com16", "2016 mayor (first round)", "com", 2016.43, "com16_l.zip", "com16_t.zip", "str16.zip"),
    ("ref16", "2016 Constitutional referendum", "ref", 2016.92, "ref16.csv", None, "str16_ref.zip"),
    ("pol18", "2018 Camera (list votes)", "general", 2018.17, "pol18_l.zip", "pol18_t.zip", "str18.zip"),
    ("reg18", "2018 Lombardy regional", "regional", 2018.17, "reg18_l.zip", "reg18_t.zip", "str18.zip"),
    ("eu19",  "2019 European Parliament", "euro", 2019.40, "eu19_l.zip", "eu19_t.zip", "str19.zip"),
    ("ref20", "2020 Constitutional referendum (MP reduction)", "ref", 2020.72, "ref20.csv", None, "str20.csv"),
    ("com21", "2021 mayor (first round)", "com", 2021.76, "com21_liste.csv", "com21_riep.csv", "str21.csv"),
    ("pol22", "2022 Camera (list votes)", "general", 2022.73, "pol22_liste.csv", "pol22_riep.csv", "str22.zip"),
    ("reg23", "2023 Lombardy regional", "regional", 2023.12, "reg23_liste.csv", "reg23_riep.csv", "str23.csv"),
    ("eu24",  "2024 European Parliament", "euro", 2024.44, "eu24_liste.csv", "eu24_riep.csv", "str24.csv"),
    ("ref25", "2025 Citizenship referendum", "ref", 2025.44, "ref25.csv", None, "str25.csv"),
]


def party(name, kind):
    n = name.strip().lower()
    if kind == "com":
        if "sala" in n: return "Sala"
        if "bernardo" in n: return "Bernardo"
        if "parisi" in n: return "Parisi"
        if "pisapia" in n: return "Pisapia"
        if "moratti" in n: return "Moratti"
        return "Other"
    if n.startswith("noi moderati/lupi"): return "NM"            # 2022 only; folded into FI's coalition measure, Other in the shares
    if n in ("dc", "ppi", "psi", "pds"): return {"dc": "DC / PPI", "ppi": "DC / PPI", "psi": "PSI", "pds": "PD"}[n]
    return next((v for k, v in PARTY if k in n), "Other")


def rows(name, delim=None):
    p = get(SRC[name], RAW / name, headers=A)
    if p.suffix == ".zip":
        import zipfile
        with zipfile.ZipFile(p) as z:
            f = next(n for n in z.namelist() if n.endswith(".csv"))
            data = z.read(f)
    else:
        data = p.read_bytes()
    try: txt = data.decode("utf-8-sig")
    except UnicodeDecodeError: txt = data.decode("cp1252")
    lines = txt.splitlines()
    if not lines: return []
    if delim is None:
        delim = "," if lines[0].count(",") > lines[0].count(";") else ";"
    return list(csv.DictReader(lines, delimiter=delim))


def italy(c, U):
    import numpy as np, shapely
    from pyproj import Transformer
    RAW.mkdir(parents=True, exist_ok=True)
    tr = Transformer.from_crs(4326, 32632, always_xy=True)
    proj = lambda g: shapely.transform(g, lambda a: np.column_stack(tr.transform(a[:, 0], a[:, 1])))
    ids = [u["id"] for u in U]; ug = [proj(u["geometry"]) for u in U]; tree = shapely.STRtree(ug)

    # civico coordinates: (via, numero, suffix) -> mean point, with fallbacks to (via, numero) and to the street
    pt = defaultdict(list); pn = defaultdict(list); pv = defaultdict(list)
    for r in rows("civ.zip"):
        try: x, y = tr.transform(float(r["LONG_WGS84"]), float(r["LAT_WGS84"]))
        except ValueError: continue
        v, n = r["CODICE_VIA"], r["NUMERO"].strip()
        for suf in {(r["LETTERA"] or r["BARRA"] or "").strip().upper(), (r["BARRA"] or "").strip().upper(), (r["BARRA2"] or "").strip().upper()} - {""}:
            pt[(v, n, suf)].append((x, y))
        pn[(v, n)].append((x, y)); pv[v].append((x, y))
    mean = lambda L: (sum(p[0] for p in L) / len(L), sum(p[1] for p in L) / len(L))
    PT = {k: mean(L) for k, L in pt.items()}; PN = {k: mean(L) for k, L in pn.items()}; PV = {k: mean(L) for k, L in pv.items()}
    cache = {}

    def nil(x, y):
        k = (round(x), round(y))
        if k not in cache:
            p = shapely.Point(x, y); hit = tree.query(p, predicate="within")
            if len(hit): cache[k] = ids[hit[0]]
            else:
                j = int(tree.nearest(p)); cache[k] = ids[j] if ug[j].distance(p) < 300 else None
        return cache[k]

    def sezioni(name):
        """sezione -> {NIL id: number of civici}"""
        out = defaultdict(lambda: defaultdict(float)); how = defaultdict(int)
        for r in rows(name):
            v = r.get("CODICE_VIA") or r.get("CodVia") or ""
            n = (r.get("CIVICO") or r.get("Civico") or "").strip()
            s = (r.get("BARRATO") or r.get("Barrato") or "").strip().upper()
            sez = (r.get("SEZIONE") or r.get("Sezione") or "").strip()
            if not v or not sez: continue
            if (v, n, s) in PT: p = PT[(v, n, s)]; how["civico"] += 1
            elif (v, n) in PN: p = PN[(v, n)]; how["numero"] += 1
            elif v in PV: p = PV[v]; how["via"] += 1
            else: how["none"] += 1; continue
            u = nil(*p)
            if u is None: how["outside"] += 1; continue
            out[sez][u] += 1
        print(f"  {name}: {len(out)} sezioni with civici; civici placed {dict(how)}")
        return out

    geo = {}
    for _, _, _, _, _, _, s_name in ELECTIONS:
        if s_name not in geo:
            geo[s_name] = sezioni(s_name)
    M = defaultdict(dict); RAWV = defaultdict(dict); E = []; lost = {}
    for eid, label, kind, date, fl, fr, s_name in ELECTIONS:
        g = geo[s_name]
        el = {}; votes = defaultdict(lambda: defaultdict(float))
        if kind == "ref":
            for r in rows(fl):
                sz = r["Sezione"].strip()
                el[sz] = (float(r["Elettori"] or 0), float(r["Votanti"] or 0))
                votes[sz]["Yes"] += float(r.get("Si") or r.get("Sì") or 0)
                votes[sz]["No"] += float(r.get("No") or 0)
        else:
            for r in rows(fr):
                el[r["Sezione"].strip()] = (float(r["Elettori"] or 0), float(r["Votanti"] or 0))
            for r in rows(fl):
                sz = r["Sezione"].strip()
                lnm = (r.get("Lista") or r.get("Descrizione") or "").strip()
                votes[sz][lnm] += float(r["Voti"] or 0)
        acc = defaultdict(lambda: defaultdict(float)); rv = defaultdict(lambda: [0.0, 0.0]); miss = [0, 0]
        for s, (e, v) in el.items():
            if s not in g: miss[0] += 1; miss[1] += e; continue
            tot = sum(g[s].values())
            for u, n in g[s].items():
                w = n / tot; rv[u][0] += w * e; rv[u][1] += w * v
                for name, x in votes[s].items():
                    grp = name if kind == "ref" else party(name, kind)
                    acc[u][grp] += w * x
        lost[eid] = f"{miss[0]} sezioni, {round(miss[1])} electors"
        E.append({"id": eid, "label": label, "kind": kind, "date": date})
        for u, d in acc.items():
            t = sum(d.values())
            if t < 30: continue
            RAWV[u][eid] = {n: 100 * x / t for n, x in d.items()}
            sh = defaultdict(float)
            for n, x in d.items(): sh["Other" if n == "NM" else n] += x
            sh_d = {n: round(100 * x / t, 1) for n, x in sorted(sh.items(), key=lambda a: (-a[1], a[0])) if x > 0}
            if rv[u][0] > 0:
                M[u][eid] = [round(100 * rv[u][1] / rv[u][0], 1), round(rv[u][0]), sh_d]
            else:
                M[u][eid] = [None, None, sh_d]
    print("  sezioni with no civici in the stradario (left out):", lost)

    D = {}
    for u, m in M.items():
        r = RAWV[u]
        D[u] = {"cdx22": round(sum(r["pol22"].get(p, 0) for p in CDX22), 1) if "pol22" in r else None,
                "pd_chg": round(m["eu24"][2].get("PD", 0) - m["pol22"][2].get("PD", 0), 1) if "eu24" in m and "pol22" in m else None}
    ids_ = [e["id"] for e in E if e["kind"] in ("general", "euro")]
    return {"elections": E, "colors": COL,
            "series": [{"n": p, "c": COL[p], "ids": ids_, "parties": [p]} for p in PARTIES],
            "series_note": "share of list votes, Camera and European Parliament elections",
            "derived": [{"id": "cdx22", "label": "Centre-right coalition share 2022 (FdI + Lega + FI + Noi Moderati)", "fmt": "pct"},
                        {"id": "pd_chg", "label": "Change in the PD vote 2022→24", "fmt": "pp", "div": 10}],
            "m": dict(M), "d": D,
            "source": "Comune di Milano open data (dati.comune.milano.it): results per sezione elettorale (1999–2025 across Camera, "
                      "European Parliament, Lombardy regional, mayor, and referendums), spread over NIL by the civici each sezione serves "
                      "(stradario elettorale joined to the civici with coordinates, EPSG:32632). The 1999 European vote uses the 2001 stradario. "
                      "Shares are of valid list or candidate votes; turnout is votanti over elettori where elettori is published."}
