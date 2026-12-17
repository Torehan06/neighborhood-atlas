(async()=>{
const I=I18n,A=AtlasApp;
await I.load(['common','cities','atlas','discover','ankara','directory','controls','story','terms']);
I.apply();
document.title=I.t('atlas.title',{city:'Ankara'});
document.querySelector('#title').textContent=I.t('atlas.header.title',{city:'Ankara'});
addEventListener('atlas-lang',()=>location.reload());
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf=n=>I.n(n);
const clip=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const SEQ=['#fbf3d5','#f6d98f','#f2b14f','#e4802f','#cc4f25','#a12b1f','#5e1717'];
const HEAT=['#2166ac','#67a9cf','#d1e5f0','#f7f7f7','#fddbc7','#ef8a62','#b2182b'];
const DIV=['#7f4f24','#b08055','#ddc4a5','#f3efe6','#a8d5a2','#4fa765','#1c6b3a'];
const POL=['#f2a900','#f6c75a','#f9e3b0','#f5f1ea','#f2b0ab','#e2605a','#c0161f'];
/* dark theme: lightness runs dark to bright and diverging midpoints are dark, so low values sit back on the dark map */
const DK=new Map([[SEQ,['#3b2b21','#5f3a22','#874a24','#ae5e27','#d27b31','#eea24c','#fbd48c']],[HEAT,['#5fa2e0','#3b78ad','#2d4a63','#36393d','#6a3a33','#ad503d','#ee7b5c']],[DIV,['#c98b50','#8f6339','#54412e','#36393d','#2e5a3b','#3f9057','#70c584']],[POL,['#f2a900','#b38a2c','#665636','#3a3b3d','#6b3a39','#b33f3c','#ec4b45']]]);const R=p=>document.documentElement.dataset.theme==='dark'&&DK.get(p)||p;
const PARTY={'CHP':'#d7191c','AK Parti':'#f2a900','YENİDEN REFAH':'#1b8a3c','MHP':'#a3262a','İYİ Parti':'#3aa6d8','DEM Parti':'#7b3fa0','HDP':'#7b3fa0','YEŞİL SOL':'#7b3fa0','ZP':'#1f3f8f','BBP':'#5b2c83','SP':'#6d9c3a','DSP':'#4a7fb5','DP':'#9b5d3b','Bağımsız':'#8a8a8a','Diğer':'#bbbbbb',
 'Evet':'#f2a900','Hayır':'#d7191c','Recep Tayyip Erdoğan':'#f2a900','Kemal Kılıçdaroğlu':'#d7191c','Ekmeleddin İhsanoğlu':'#d7191c','Muharrem İnce':'#d7191c','Selahattin Demirtaş':'#7b3fa0','Meral Akşener':'#3aa6d8','Sinan Oğan':'#1f3f8f','Temel Karamollaoğlu':'#6d9c3a','Doğu Perinçek':'#555'};
const ERA_C={R:'#b5a46a',G:'#c7522a',O:'#6b4226',A:'#e5c185',K:'#74a892',T:'#3d5a80',S:'#008080',V:'#9bc53d',U:'#e63946',I:'#555',C:'#8d6cab'};
const MIX2={university:[I18n.t('ankara.university_degree'),I18n.t('ankara.medium')],graduate:[I18n.t('ankara.graduate_degree_master_s_phd'),I18n.t('atlas.legend.low')],middle_aged:[I18n.t('ankara.middle_aged_40_64'),I18n.t('ankara.medium')],civil_servants:[I18n.t('ankara.civil_servants_devlet_memurlar'),I18n.t('atlas.legend.low')]};
const mixv=(p,k)=>k in MIX2?(p.mix2?.[k]??null):p.mix[k];
const MIX={students:I18n.t('ankara.students'),young_pros:I18n.t('ankara.young_pros_25_35'),white_collar:I18n.t('ankara.white_collar'),families_kids:I18n.t('ankara.families_with_kids'),large_families:I18n.t('ankara.large_families'),retirees:I18n.t('ankara.retirees'),affluent:I18n.t('ankara.affluent'),hs_or_less:I18n.t('ankara.high_school_or_less'),blue_collar:I18n.t('ankara.blue_collar'),migrants:I18n.t('ankara.migrants_refugees'),state_military:I18n.t('ankara.state_military_housing'),villagers:I18n.t('ankara.villagers')};
let D,F=[],byId={},sel=null,lay,railL,distL,map,matchScore={},metricsLoaded=false,MET_P=null;
const PROF_P=new Map(),CORE_IDS=new Set(['density','pop','area']);
const CRC=(()=>{const t=new Uint32Array(256);for(let i=0;i<256;i++){let c=i;for(let k=0;k<8;k++)c=c&1?0xedb88320^(c>>>1):c>>>1;t[i]=c}return s=>{let c=0xffffffff;for(const b of new TextEncoder().encode(s))c=t[(c^b)&255]^(c>>>8);return(c^0xffffffff)>>>0}})();
const bucketOf=(id,n)=>n<=1?'00':String(CRC(id)%n).padStart(2,'0');
const unpackGeom=(pack,idx)=>{const s=pack.scale,[ox,oy]=pack.origin,polys=pack.g[idx];
  const dec=r=>{const out=[];let x=0,y=0;for(let i=0;i<r.length;i+=2){x+=r[i];y+=r[i+1];out.push([ox+x/s,oy+y/s])}if(out.length)out.push([out[0][0],out[0][1]]);return out};
  return polys.length===1?{type:'Polygon',coordinates:polys[0].map(dec)}:{type:'MultiPolygon',coordinates:polys.map(p=>p.map(dec))}};
function loadMetrics(){
  if(metricsLoaded)return Promise.resolve();
  return MET_P||(MET_P=fetch('metrics.json',{cache:'no-cache'}).then(r=>r.json()).then(M=>{
    for(const [id,v] of Object.entries(M))if(byId[id])Object.assign(byId[id].p,v);
    metricsLoaded=true;
  }));
}
function loadProfile(id){
  const p=byId[id]?.p;
  if(!p||p._full)return Promise.resolve();
  const bkt=bucketOf(id,D.buckets||1);
  if(!PROF_P.has(bkt))PROF_P.set(bkt,fetch(`profiles/${bkt}.json`,{cache:'no-cache'}).then(r=>r.json()).then(P=>{
    for(const [uid,v] of Object.entries(P))if(byId[uid])Object.assign(byId[uid].p,v,{_full:true});
  }));
  return PROF_P.get(bkt);
}
let TH=null,casings=[],distGeo=null;const T=()=>TH||(TH=(s=>Object.fromEntries(['sel','edge','nodata','ink','casing'].map(k=>[k,s.getPropertyValue('--'+k).trim()])))(getComputedStyle(document.documentElement)));
addEventListener('atlas-theme',()=>{TH=null;if(lay){lay.setStyle(style);legend()}distGeo?.setStyle({color:T().ink});casings.forEach(l=>l.setStyle({color:T().casing}))});

const POI_G={food:I18n.t('ankara.restaurants_caf_s_bars'),cafe:I18n.t('atlas.amen.cafe'),grocery:I18n.t('ankara.grocers_bakeries_markets'),shops:I18n.t('ankara.all_shops'),pharmacy:I18n.t('atlas.amen.pharmacy'),school:I18n.t('ankara.schools_kindergartens'),health:I18n.t('ankara.clinics_doctors_hospitals'),worship:I18n.t('atlas.amen.worship'),library:I18n.t('atlas.amen.library'),cinema:I18n.t('atlas.amen.cinema'),theatre:I18n.t('atlas.amen.theatre'),museum:I18n.t('ankara.museums'),bank:I18n.t('ankara.banks_atms'),sport:I18n.t('ankara.sports_facilities')};
const ESS={ess800:I.t('terms.all'),grocery800:I.t('terms.shop'),pharmacy800:I.t('atlas.amen.pharmacy'),school800:I.t('atlas.amen.school'),park800:I.t('terms.park'),transit800:I.t('terms.stop')};
const ERD={'2010referandum':I18n.t('ankara.2010_referendum_yes'),'2014cb':I18n.t('ankara.2014_presidential_erdo_an'),'2017referandum':I18n.t('ankara.2017_referendum_yes'),'2018cb':I18n.t('ankara.2018_presidential_erdo_an'),'2023cb1tur':I18n.t('ankara.2023_round_1_erdo_an'),'2023cb2tur':I18n.t('ankara.2023_runoff_erdo_an')};
const LOCALY={'2009':I18n.t('ankara.2009'),'2014':I18n.t('ankara.2014'),'2019':I18n.t('ankara.2019'),'2024':I18n.t('ankara.2024')};
const KURD={'2014cb':I18n.t('ankara.2014_presidential_demirta'),'2015Haziran':I18n.t('ankara.june_2015_hdp'),'2015Kasim':I18n.t('ankara.nov_2015_hdp'),'2018':I18n.t('ankara.2018_hdp'),'2023':I18n.t('ankara.2023_ye_il_sol_ysp')};
const TURN={'2019yerel':I18n.t('ankara.2019_local'),'2023':I18n.t('ankara.2023_general'),'2023cb2tur':I18n.t('ankara.2023_runoff'),'2024yerel':I18n.t('ankara.2024_local')};
const WINS={'2024yerel':I18n.t('ankara.2024_district_mayor'),'2019yerel':I18n.t('ankara.2019_district_mayor'),'2014yerel':I18n.t('ankara.2014_district_mayor'),'2023':I18n.t('ankara.2023_general'),'2018':I18n.t('ankara.2018_general'),'2015Kasim':I18n.t('ankara.nov_2015_general'),'2015Haziran':I18n.t('ankara.june_2015_general'),'2011':I18n.t('ankara.2011_general')};
const per1k=(f,n)=>n!=null&&f.pop2023>=1000?1000*n/f.pop2023:null;
const pct=v=>I.pct(v);
const AGEC={low:I18n.t('ankara.low_confidence'),district:I18n.t('ankara.district_average')};
const LAYERS=[
 {grp:I18n.t('atlas.grp.people'),id:'density',label:I18n.t('atlas.layer.density'),tag:'measured',v:f=>f.pop2023?f.density:null,fmt:v=>I.perKm2(v)},
 {grp:I18n.t('atlas.grp.people'),id:'pop',label:I18n.t('ankara.population_2023'),tag:'measured',v:f=>f.pop2023,fmt:nf},
 {grp:I18n.t('atlas.grp.people'),id:'growth',label:I18n.t('ankara.then_vs_now_voter_growth_2014_24'),tag:'measured',v:f=>f.growth_14_24,fmt:v=>(v>0?'+':'')+v+'%',div:[-40,0,150]},
 {grp:I18n.t('atlas.grp.people'),id:'newc',label:I18n.t('ankara.newcomers_since_2019_net_voter_roll_grow'),tag:'measured',v:f=>f.newcomers,fmt:v=>I.pct(v),steps:[0,5,10,15,25,40,101]},
 {grp:I18n.t('atlas.grp.people'),id:'medage',label:I18n.t('ankara.median_age_estimated'),tag:'model',v:f=>f.age&&f.age.conf!=='district'?f.age.median:null,fmt:v=>Math.round(v)+' yrs'},
 {grp:I18n.t('atlas.grp.people'),id:'old65',label:I18n.t('ankara.aged_65_estimated'),tag:'model',v:f=>f.age&&f.age.conf!=='district'?f.age.p65:null,fmt:v=>I.pct(v)},
 {grp:I18n.t('atlas.grp.people'),id:'area',label:I18n.t('atlas.compare.row.area'),tag:'measured',v:f=>f.area_km2,fmt:v=>v<10?I.n(v,2):I.n(v,0)},
 {grp:I18n.t('ankara.land_and_hazards'),id:'heat',label:I18n.t('ankara.summer_heat_ground_temperature_vs_city_c'),tag:'measured',v:f=>f.pop2023>=200&&(f.land?.heat_passes||0)>=4?f.land.heat:null,fmt:v=>(v>0?'+':'')+I.n(v,1)+' °C',div:[-4,0,4],pal:HEAT,divlab:['cooler','city_avg','hotter'].map(k=>I.t('atlas.legend.'+k))},
 {grp:I18n.t('ankara.land_and_hazards'),id:'slope',label:I18n.t('atlas.layer.slope'),tag:'measured',v:f=>f.land?.slope??null,fmt:v=>I.pct(v,1)},
 {grp:I18n.t('ankara.land_and_hazards'),id:'elev',label:I18n.t('atlas.layer.elev'),tag:'measured',v:f=>f.land?.elev_m??null,fmt:v=>Math.round(v)+' m'},
 {grp:I18n.t('ankara.land_and_hazards'),id:'flood',label:I18n.t('ankara.flood_callouts_per_1_000_residents_2017_'),tag:'measured',v:f=>f.hazard?.flood_per1k??null,fmt:v=>I.n(v,1)},
 {grp:I18n.t('ankara.land_and_hazards'),id:'road',label:I18n.t('atlas.layer.road'),tag:'measured',v:f=>f.hazard?.road100??null,fmt:v=>I.pct(v)},
 {grp:I18n.t('ankara.land_and_hazards'),id:'fault',label:I18n.t('ankara.distance_to_nearest_mapped_active_fault'),tag:'measured',v:f=>f.hazard?.fault_km??null,fmt:v=>I.n(v,1)+' km'},
 {grp:I18n.t('ankara.land_and_hazards'),id:'walkscore',label:I18n.t('ankara.walkability_0_100'),tag:'derived',v:f=>f.walk?.score??null,fmt:v=>Math.round(v)},
 {grp:I18n.t('atlas.grp.people'),id:'kids',label:I18n.t('ankara.under_18_share_proxy'),tag:'measured',v:f=>f.adult_share==null||f.adult_share<45||f.pop2023<2000?null:100-f.adult_share,fmt:v=>I.pct(v)},
 {grp:I18n.t('atlas.grp.transit'),id:'resrail',label:I18n.t('atlas.layer.rail'),tag:'OSM + TÜİK',v:f=>f.access.rail800,fmt:pct,steps:[0,10,25,50,75,90,100]},
 {grp:I18n.t('atlas.grp.transit'),id:'resrailb',label:I18n.t('ankara.once_dikimevi_natoyolu_opens'),tag:'OSM + TÜİK',v:f=>f.access.rail800_built,fmt:pct,steps:[0,10,25,50,75,90,100]},
 {grp:I18n.t('atlas.grp.transit'),id:'m5',label:I18n.t('ankara.minutes_saved_when_dikimevi_natoyolu_ope'),tag:'model',sub:()=>Object.entries(D.dests),v:(f,s)=>f.pop2023?(f.commute_built?.[s]!=null?f.commute[s]-f.commute_built[s]:0):null,fmt:v=>v+' min',steps:[0,1,3,5,8,12,99]},
 {grp:I18n.t('atlas.grp.transit'),id:'bus300',label:I18n.t('atlas.layer.bus'),tag:'EGO + TÜİK',v:f=>f.access.bus300,fmt:pct,steps:[20,40,60,75,85,95,100]},
 {grp:I18n.t('atlas.grp.transit'),id:'stops',label:I18n.t('ankara.bus_stops_per_km'),tag:'EGO',v:f=>f.area_km2>0.05?f.urban.bus_stops/f.area_km2:null,fmt:v=>I.n(v,1)},
 {grp:I18n.t('atlas.grp.transit'),id:'rail',label:I18n.t('ankara.area_within_800_m_of_rail'),tag:'model',v:f=>f.pop2023||f.rail.share800?f.rail.share800:null,fmt:v=>I.pct(v)},
 {grp:I18n.t('atlas.grp.transit'),id:'walk',label:I18n.t('ankara.walk_to_nearest_station'),tag:'model',v:f=>f.rail.median_m,fmt:v=>v>=1000?(v/1000).toFixed(1)+' km':v+' m'},
 {grp:I18n.t('atlas.grp.transit'),id:'commute',label:I18n.t('ankara.commute_time_no_car'),tag:'model',sub:()=>Object.entries(D.dests),v:(f,s)=>f.commute[s],fmt:v=>v+' min'},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'cover',label:I18n.t('ankara.building_footprint_coverage'),tag:'OSM',v:f=>f.urban.cover,fmt:v=>I.pct(v,1)},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'bldg',label:I18n.t('ankara.buildings_per_km'),tag:'ABB',v:f=>f.urban.bldg_km2,fmt:nf},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'pre07',label:I18n.t('ankara.buildings_from_before_the_2007_earthquak'),tag:'ABB',v:f=>f.urban.pre2007,fmt:v=>I.pct(v),steps:[10,25,40,55,70,85,101]},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'code18',label:I18n.t('ankara.buildings_under_the_2018_earthquake_code'),tag:'ABB',v:f=>f.urban.code2018,fmt:v=>I.pct(v),steps:[1,2,5,10,20,30,101]},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'osmdone',label:I18n.t('ankara.osm_building_completeness_osm_abb_count'),tag:'OSM + ABB',v:f=>f.urban.osm_done,fmt:v=>I.pct(v),steps:[20,40,60,70,85,95,101]},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'fp',label:I18n.t('atlas.layer.fp'),tag:'OSM',v:f=>f.urban.fp_med,fmt:v=>nf(v)+' m²'},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'inter',label:I18n.t('atlas.walk.inter'),tag:'OSM',v:f=>f.urban.inter_km2,fmt:v=>nf(v)},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'greenpct',label:I18n.t('atlas.layer.green'),tag:'OSM',v:f=>f.urban.green_pct,fmt:v=>I.pct(v,1)},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'greenpc',label:I18n.t('atlas.layer.greenpc'),tag:'OSM + TÜİK',v:f=>f.urban.green_pc,fmt:v=>nf(v)+' m²'},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'fl',label:I18n.t('ankara.typical_floors_homes'),tag:'OSM / estimate',v:f=>f.floors.typ,fmt:v=>v+' fl',steps:[2,4,6,8,10,13,99]},
 {grp:I18n.t('atlas.prof.streets_bldgs'),id:'fmax',label:I18n.t('ankara.tallest_common_buildings'),tag:'OSM / estimate',v:f=>f.floors.max,fmt:v=>v+' fl',steps:[4,8,12,16,20,30,99]},
 {grp:I18n.t('atlas.prof.amenities'),id:'ess',label:I18n.t('ankara.everyday_essentials_within_800_m'),tag:'OSM + Overture + TÜİK',sub:()=>Object.entries(ESS),v:(f,s)=>f.access[s],fmt:pct,steps:[10,30,50,70,85,95,100]},
 {grp:I18n.t('atlas.prof.amenities'),id:'poi',label:I18n.t('ankara.amenities_per_1_000_residents'),tag:'OSM + Overture',sub:()=>Object.entries(POI_G),v:(f,s)=>per1k(f,f.urban.poi[s]),fmt:v=>I.n(v,1)},
 {grp:I18n.t('atlas.prof.amenities'),id:'poikm',label:I18n.t('ankara.amenities_per_km'),tag:'OSM + Overture',sub:()=>Object.entries(POI_G),v:(f,s)=>f.area_km2>0.05?f.urban.poi[s]/f.area_km2:null,fmt:v=>I.n(v,1)},
 {grp:I18n.t('atlas.prof.amenities'),id:'div',label:I18n.t('ankara.amenity_mix_diversity_0_1'),tag:'OSM + Overture',v:f=>f.urban.poi_div,fmt:v=>I.n(v,2)},
 {grp:I18n.t('ankara.politics'),id:'erd',label:I18n.t('ankara.erdo_an_yes_share'),tag:'measured',sub:()=>Object.entries(ERD),v:(f,s)=>f.pol.erd[s],fmt:v=>I.pct(v,0),polE:true},
 {grp:I18n.t('ankara.politics'),id:'cb23',label:I18n.t('ankara.2023_runoff_k_l_daro_lu_share'),tag:'measured',v:f=>f.cb2023_r2?.shares?.['Kemal Kılıçdaroğlu']??null,fmt:v=>I.pct(v,0),pol:true},
 {grp:I18n.t('ankara.politics'),id:'cumhur',label:I18n.t('ankara.district_mayor_race_akp_mhp_bbp_share'),tag:'measured',sub:()=>Object.entries(LOCALY),v:(f,s)=>f.pol.cumhur[s],fmt:v=>I.pct(v,0),steps:[20,30,40,50,60,70,101]},
 {grp:I18n.t('ankara.politics'),id:'swing',label:I18n.t('atlas.el_derived.swing.8434add7'),tag:'measured',v:f=>f.pol.swing_19_24,fmt:v=>(v>0?'+':'')+I.n(v,1)+' pp',div:[-30,0,30],divlab:['−30 pp','0','+30 pp']},
 {grp:I18n.t('ankara.politics'),id:'kurd',label:I18n.t('ankara.hdp_ysp_dem'),tag:'measured',sub:()=>Object.entries(KURD),v:(f,s)=>f.pol.kurd[s],fmt:v=>I.pct(v,1),steps:[1,2,3,5,8,12,101]},
 {grp:I18n.t('ankara.politics'),id:'iyi',label:I18n.t('ankara.i_yi_parti_share'),tag:'measured',sub:()=>[['2018','2018 general'],['2023','2023 general']],v:(f,s)=>f.pol.iyi[s],fmt:v=>I.pct(v,1)},
 {grp:I18n.t('ankara.politics'),id:'enp',label:I18n.t('ankara.party_fragmentation_2023_effective_no_of'),tag:'measured',v:f=>f.pol.enp23,fmt:v=>I.n(v,2)},
 {grp:I18n.t('ankara.politics'),id:'turn',label:I18n.t('atlas.layer.turnout'),tag:'measured',sub:()=>Object.entries(TURN),v:(f,s)=>f.pol.turnout[s],fmt:v=>I.pct(v,1)},
 {grp:I18n.t('ankara.politics'),id:'dturn',label:I18n.t('atlas.el_derived.turn_19_24.5beff90c'),tag:'measured',v:f=>f.pol.turn_19_24,fmt:v=>(v>0?'+':'')+I.n(v,1)+' pp',div:[-15,0,15],divlab:['−15 pp','0','+15 pp']},
 {grp:I18n.t('ankara.politics'),id:'win',label:I18n.t('ankara.winner'),tag:'measured',sub:()=>Object.entries(WINS),cat:(f,s)=>f.pol.win[s]??null,cats:()=>Object.entries(PARTY).filter(([k])=>k!=='Diğer').map(([k,c])=>[k,k,c])},
 {grp:I18n.t('ankara.estimates_and_models'),id:'biz',label:I18n.t('ankara.typical_commercial_floors'),tag:'estimate',v:f=>f.floors.biz,fmt:v=>v+' fl',steps:[1,2,3,5,7,12,99]},
 {grp:I18n.t('ankara.estimates_and_models'),id:'era',label:I18n.t('ankara.dominant_building_era'),tag:'estimate',cat:f=>f.era.split('/')[0],cats:()=>Object.entries(D.eras).map(([k,n])=>[k,n,ERA_C[k]])},
 {grp:I18n.t('ankara.estimates_and_models'),id:'renew',label:I18n.t('ankara.urban_renewal_intensity'),tag:'estimate',cat:f=>String(f.renewal),cats:()=>[['0','None','#e9e4d8'],['1','Some','#f2b14f'],['2','Major','#c7161f']]},
 {grp:I18n.t('ankara.estimates_and_models'),id:'ses',label:I18n.t('ankara.wealth_level_1_5'),tag:'estimate',v:f=>f.pop2023>200?f.ses:null,fmt:v=>I.n(v,1),steps:[1.5,2,2.5,3,3.5,4,5]},
 {grp:I18n.t('ankara.estimates_and_models'),id:'rent',label:I18n.t('ankara.rent_per_m_late_2026'),tag:'model',v:f=>f.rent_m2,fmt:v=>I.cur(v,'TRY')},
 {grp:I18n.t('ankara.estimates_and_models'),id:'sale',label:I18n.t('ankara.sale_price_per_m'),tag:'model',v:f=>f.sale_m2,fmt:v=>I.cur(v,'TRY')},
 {grp:I18n.t('ankara.estimates_and_models'),id:'mix',label:I18n.t('atlas.grp.who'),tag:'estimate',sub:()=>[...Object.entries(MIX),...Object.entries(MIX2).map(([k,[n,c]])=>[k,n+' ('+c+')'])],v:(f,s)=>f.pop2023>200?mixv(f,s):null,fmt:v=>v+'/100',steps:[5,15,30,45,60,75,101]},
 {grp:I18n.t('ankara.estimates_and_models'),id:'arch',label:I18n.t('ankara.archetype_score'),tag:'estimate',sub:()=>D.archetypes.map(a=>[a.id,a.name]),v:(f,s)=>f.arch[s],fmt:v=>v+'/100',steps:[10,25,40,55,70,85,101]},
 {grp:I18n.t('ankara.estimates_and_models'),id:'top',label:I18n.t('ankara.strongest_archetype'),tag:'estimate',cat:f=>f.top_arch[0],cats:()=>D.archetypes.map((a,i)=>[a.id,a.name,ARCHC[i]])},
 {grp:I18n.t('ankara.estimates_and_models'),id:'match',label:I18n.t('ankara.my_match_score'),tag:'model',v:f=>matchScore[f.id]??null,fmt:v=>Math.round(v)+'/100',steps:[20,35,50,60,70,80,101]},
];
const ARCHC=['#8d6cab','#e4002b','#6b4226','#008080','#9bc53d','#74a892','#b5a46a','#c7522a','#ff7b00','#3d5a80','#e5c185','#f2a900','#0b0b10','#a8c686','#777','#00a6d6'];

// ------------------------------------------------ loading
async function load(){
  const r=await fetch('map.json',{cache:'no-cache'});
  const raw=await r.json();
  const mahalle={type:'FeatureCollection',features:raw.u.id.map((id,i)=>({
    type:'Feature',
    geometry:unpackGeom(raw.geom,i),
    properties:{id,name:raw.u.name[i],district:raw.groups[raw.u.d[i]],pop2023:raw.u.pop2023[i],density:raw.u.density[i],area_km2:raw.u.area_km2[i],dist_kizilay_km:raw.u.dist_kizilay_km[i],osb:!!raw.u.osb[i],institutional:!!raw.u.institutional[i],rural:!!raw.u.rural[i]}
  }))};
  const districts={type:'FeatureCollection',features:raw.districts.meta.map((props,i)=>({type:'Feature',properties:props,geometry:unpackGeom(raw.districts.pack,i)}))};
  return {...raw,mahalle,districts};
}

function quant(vals,k=7){const s=vals.slice().sort((a,b)=>a-b);const br=[];for(let i=1;i<=k;i++)br.push(s[Math.min(s.length-1,Math.floor(i*s.length/k)-1)]);return br}

let cur={id:'density',sub:null,breaks:null};
function current(){return LAYERS.find(l=>l.id===cur.id)}
function computeBreaks(){
  const L=current();
  if(L.cat){cur.breaks=null;return}
  const vals=F.map(f=>L.v(f.p,cur.sub)).filter(v=>v!=null&&isFinite(v));
  if(L.div){cur.breaks=null;cur.lo=L.div[0];cur.hi=L.div[2];return}
  if(L.pol||L.polE){cur.breaks=null;return}
  const pos=vals.filter(v=>v>0);
  cur.breaks=L.steps||(pos.length&&pos.length<vals.length*0.6?[0,...quant(pos,6)]:quant(vals));
}
function colorOf(p){
  const L=current();
  if(L.cat){const k=L.cat(p,cur.sub);if(k==null)return null;const c=L.cats().find(x=>x[0]===k);return c?c[2]:'#bbb'}
  const v=L.v(p,cur.sub);if(v==null||!isFinite(v))return null;
  if(L.div){const t=v<0?3-3*clip(v/cur.lo):3+3*clip(v/cur.hi);return R(L.pal||DIV)[Math.round(t)]}
  if(L.pol){return R(POL)[Math.round(clip((v-20)/60)*6)]}
  if(L.polE){return R(POL)[Math.round(clip((80-v)/60)*6)]}
  const b=cur.breaks;if(!b)return null;for(let i=0;i<b.length;i++)if(v<=b[i])return R(SEQ)[i];return R(SEQ)[6];
}
function style(feat){
  const c=colorOf(feat.properties);const on=sel&&feat.properties.id===sel;
  return {fillColor:c||'transparent',fillOpacity:c?0.86:0,color:on?T().sel:(c?T().edge:T().nodata),weight:on?3:0.5,dashArray:c?null:'2 3'};
}
let collapsed=false;
function legend(){
  const L=current();let h=`<b>${esc(L.label)}${cur.sub?': '+esc(subName()):''} <span class="est">${esc(I.has('atlas.tag.'+L.tag)?I.t('atlas.tag.'+L.tag):L.tag)}</span></b>`;
  if(L.cat){const used=new Set(F.map(f=>L.cat(f.p,cur.sub)));h+='<div class="cats">'+L.cats().filter(c=>used.has(c[0])).map(c=>`<span><i style="background:${c[2]}"></i>${esc(c[1])}</span>`).join('')+'</div>'}
  else if(L.div){const lb=L.divlab||[`${I18n.esc(I18n.t('ankara.shrank'))} ${cur.lo}%`,'0',`${I18n.esc(I18n.t('ankara.grew'))}${cur.hi}%+`];h+=`<div class="ramp">${R(L.pal||DIV).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab">${lb.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`}
  else if(L.pol){h+=`<div class="ramp">${R(POL).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab"><span>${I18n.esc(I18n.t('ankara.erdo_an_80'))}</span><span>50/50</span><span>${I18n.esc(I18n.t('ankara.k_l_daro_lu_80'))}</span></div>`}
  else if(L.polE){h+=`<div class="ramp">${R(POL).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab"><span>80%+</span><span>50%</span><span>${I18n.esc(I18n.t('ankara.20_or_less'))}</span></div>`}
  else{const b=cur.breaks;const f0=L.fmt;h+=`<div class="ramp">${R(SEQ).map(c=>`<i style="background:${c}"></i>`).join('')}</div><div class="rlab"><span>${I18n.esc(I18n.t('atlas.legend.low'))}</span><span>≤${esc(f0(b[2]))}</span><span>≤${esc(f0(b[4]))}</span><span>${I18n.esc(I18n.t('atlas.legend.high'))}</span></div>`}
  h+='<div class="rlab"><span>'+esc(I.t('atlas.legend.nodata'))+'</span></div>';
  if(!L.cat&&document.documentElement.dataset.ui==='2'){
    // Ankara's "walk" measures distance, whereas the world atlas uses that id for walkability.
    const key={walkscore:'walk',resrail:'rail',greenpct:'green',density:'density',pop:'pop',heat:'heat',
      slope:'slope',elev:'elev',road:'road',cover:'cover',inter:'inter',greenpc:'greenpc'}[L.id];
    if(key)h+='<p class="leg-def">'+esc(I.t('atlas.def.'+key,{city:'Ankara'}))+'</p>';
    h+=A.legendHistogram({values:F.map(f=>L.v(f.p,cur.sub)),selected:byId[sel]?L.v(byId[sel].p,cur.sub):null,colorFn:()=> 'var(--data)'});
  }
  const box=$('#legend');
  if(document.documentElement.dataset.ui==='2'){
    const i=h.indexOf('</b>')+4;
    h='<div class="leg-head">'+h.slice(0,i)+'<button class="leg-toggle" aria-expanded="'+!collapsed+'">'+esc(I.t(collapsed?'atlas.legend.more':'atlas.legend.less'))+'</button></div><div class="leg-body">'+h.slice(i)+'</div>';
  }
  box.innerHTML=h;
  box.classList.toggle('collapsed',collapsed);
  const toggle=box.querySelector('button');
  if(toggle)toggle.onclick=()=>{collapsed=!collapsed;window.requestAnimationFrame(()=>{legend();box.querySelector('button').focus()})};

}
function subName(){const L=current();if(!L.sub)return '';const s=L.sub().find(x=>x[0]===cur.sub);return s?s[1]:''}
let category='',chips,fillLayers;
function applyLayer(id,sub){
  if(category&&LAYERS.find(l=>l.id===id)?.grp!==category){category='';fillLayers();chips.render()}
  cur.id=id;const L=current();$('#layer').value=id;
  const ss=$('#sublayer');
  if(L.sub){const opts=L.sub();ss.hidden=false;ss.innerHTML=opts.map(([k,n])=>`<option value="${esc(k)}">${esc(n)}</option>`).join('');cur.sub=sub&&opts.some(o=>o[0]===sub)?sub:opts[0][0];ss.value=cur.sub}
  else{ss.hidden=true;cur.sub=null}
  A.syncUrl({layer:id,sub:cur.sub});computeBreaks();lay.setStyle(style);legend();
  window.AtlasDiscover?.update();
}
function setLayer(id,sub){
  if(!CORE_IDS.has(id)&&!metricsLoaded){loadMetrics().then(()=>setLayer(id,sub));return}
  if(id==='match'&&!Object.keys(matchScore).length){buildMatch();runMatch()}
  applyLayer(id,sub);
}

// ------------------------------------------------ profile
function bars(rows,max=100,hiN=0,cls=''){return `<div class="bars ${cls}">`+rows.map(([l,v,txt],i)=>`<div class="bar${i<hiN?' hi':''}"><span>${esc(l)}</span><span class="t"><i style="width:${clip((v??0)/max)*100}%"></i></span><em>${esc(txt??nf(v))}</em></div>`).join('')+'</div>'}
function sky(p){
  const W=380,H=120,fl=[['Homes',p.floors.typ],['Tallest',p.floors.max],['Shops/offices',p.floors.biz]];const m=Math.max(20,...fl.map(x=>x[1]));
  return `<svg class="sky" viewBox="0 0 ${W} ${H}" aria-label="${I18n.esc(I18n.t('ankara.building_heights'))}">${fl.map(([n,v],i)=>{const h=Math.max(4,(H-30)*v/m),x=20+i*125,w=90;let win='';for(let k=1;k<Math.min(v,40);k++){const y=H-18-k*(H-30)/m;win+=`<line x1="${x+8}" x2="${x+w-8}" y1="${y}" y2="${y}" stroke="var(--bg)" stroke-width="1" opacity=".5"/>`}return `<rect x="${x}" y="${H-18-h}" width="${w}" height="${h}" fill="${i==1?'var(--acc)':'var(--ink)'}" rx="2"/>${win}<text x="${x+w/2}" y="${H-18-h-5}" text-anchor="middle" font-size="13" font-weight="700" fill="var(--ink)">${v} ${I18n.esc(I18n.t('ankara.fl'))}</text><text x="${x+w/2}" y="${H-3}" text-anchor="middle" font-size="12" fill="var(--mute)">${n}</text>`}).join('')}</svg>`;
}
function chipsFor(lines){return lines.map(id=>{const L=D.rail.find(r=>r.id===id);return `<span class="chip" style="background:${L?.color||'#555'}">${esc(id==='B'?'Başkentray':id==='T'?(L?.name||id):id)}</span>`}).join(' ')}
const CONF={h:I.t('terms.h'),m:I.t('terms.m'),l:I.t('terms.l')};
let EL=null,elP=null;
function loadEl(){return elP||(elP=fetch('../elections.json',{cache:'no-cache'}).then(r=>r.json()).then(j=>EL=j))}
const EDATE={'2009yerel':2009.24,'2010referandum':2010.7,'2011':2011.45,'2014yerel':2014.25,'2014cb':2014.6,'2015Haziran':2015.43,'2015Kasim':2015.84,'2017referandum':2017.29,'2018':2018.48,'2018cb':2018.48,'2019yerel':2019.24,'2023':2023.37,'2023cb1tur':2023.37,'2023cb2tur':2023.4,'2024yerel':2024.25};
function lineChart(series,{h=170,ymax=100,ylab=v=>v+'%',xs=[2009,2011,2015,2019,2023]}={}){
  const W=380,L=30,R=8,T=8,B=20,x=t=>L+(t-2009)/(2024.5-2009)*(W-L-R),y=v=>T+(1-v/ymax)*(h-T-B);
  let g='';for(const v of [0,.25,.5,.75,1].map(k=>k*ymax)){g+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-4}" y="${y(v)+4}" text-anchor="end">${esc(ylab(Math.round(v)))}</text>`}
  for(const t of xs)g+=`<text x="${x(t+.3)}" y="${h-4}" text-anchor="middle">${t}</text>`;
  for(const s of series){const pts=s.pts.filter(p=>p[1]!=null);if(!pts.length)continue;
    g+=`<polyline fill="none" stroke="${s.c}" stroke-width="2" ${s.dash?'stroke-dasharray="4 3"':''} points="${pts.map(p=>x(p[0])+','+y(p[1])).join(' ')}"/>`+pts.map(p=>`<circle cx="${x(p[0])}" cy="${y(p[1])}" r="2.6" fill="${s.c}"><title>${esc(s.n)} · ${esc(p[2]||'')}: ${esc(ylab(Math.round(p[1]*10)/10))}</title></circle>`).join('')}
  return `<svg class="chart" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(series.map(s=>s.n).join(', '))}">${g}</svg><div class="leg">${series.map(s=>`<span><i style="background:${s.c}"></i>${esc(s.n)}</span>`).join('')}</div>`;
}
function polHistory(p){
  const m=EL?.m?.[p.id];if(!m)return `<p class="mute small">${I18n.esc(I18n.t('ankara.no_ballot_box_history_matched_this_mahal'))}</p>`;
  const lab=Object.fromEntries(EL.elections.map(e=>[e.id,e.label]));
  const get=(ids,...ps)=>ids.map(id=>[EDATE[id],m[id]?ps.reduce((a,k)=>a+(m[id][2][k]||0),0):null,lab[id]]);
  const GEN=['2011','2015Haziran','2015Kasim','2018','2023'];
  const ser=[
    {n:'Erdoğan / "Yes"',c:'#ff7a1a',dash:1,pts:get(Object.keys(ERD),'Recep Tayyip Erdoğan','Evet')},
    {n:'AK Parti',c:'#c98a00',pts:get(GEN,'AK Parti')},{n:'CHP',c:'#d7191c',pts:get(GEN,'CHP')},
    {n:'MHP',c:'#7a1c20',pts:get(GEN,'MHP')},{n:'İYİ',c:'#3aa6d8',pts:get(['2018','2023'],'İYİ Parti')},
    {n:'HDP / YSP',c:'#7b3fa0',pts:get(GEN,'HDP','YEŞİL SOL')}];
  const ids=EL.elections.map(e=>e.id).filter(id=>m[id]);
  const vmax=Math.max(...ids.map(id=>m[id][1]||0),1);
  const turn=[{n:I.t('atlas.layer.turnout'),c:'var(--ink)',pts:ids.map(id=>[EDATE[id],m[id][0],lab[id]])}];
  let h=`<p class="small" style="margin:14px 0 2px"><b>${I18n.esc(I18n.t('ankara.vote_share_since_2011'))}</b> ${esc(I.t('terms.general'))} · Erdoğan / Evet</p>${lineChart(ser)}
  <p class="small" style="margin:14px 0 2px"><b>${I18n.esc(I18n.t('atlas.layer.turnout'))}</b> ${I18n.esc(I18n.t('ankara.every_vote'))}</p>${lineChart(turn,{h:120,ymax:100})}
  <p class="small" style="margin:14px 0 2px"><b>${I18n.esc(I18n.t('atlas.el.voters'))}</b></p>${lineChart([{n:I.t('atlas.el.voters'),c:'var(--acc)',pts:ids.map(id=>[EDATE[id],m[id][1],lab[id]])}],{h:120,ymax:4*([100,250,500,750,1000,1250,2500,3750,5000,7500,10000,12500,25000,50000].find(st=>4*st>=vmax)||100000),ylab:v=>v>=1000?(v/1000).toFixed(v>=10000?0:1)+'k':String(v)})}
  <details class="el"><summary>${I18n.esc(I18n.t('atlas.cat.all'))} ${ids.length} ${I18n.esc(I18n.t('ankara.votes_winner_and_runner_up'))}</summary><table class="el">${ids.slice().reverse().map(id=>{const [t,v,s]=m[id];const e=Object.entries(s);return `<tr><td>${esc(lab[id])}</td><td><span class="dot" style="background:${PARTY[e[0][0]]||'#999'}"></span>${esc(e[0][0])} ${e[0][1].toFixed(1)}%</td><td>${e[1]?esc(e[1][0])+' '+e[1][1].toFixed(1)+'%':''}</td><td>${t==null?'–':t.toFixed(0)+'%'}</td></tr>`}).join('')}</table></details>`;
  return Directory.history(EL,p.id)+h;
}
function transitBlock(p){const a=p.access,u=p.urban;if(!p.pop2023)return '';
  let h=`<h3>${I18n.esc(I18n.t('ankara.transit_access'))} <span class="est">${I18n.esc(I18n.t('ankara.ego_osm_t_i_k'))}</span></h3><div class="kpis">
   <div><b>${a.rail800==null?'–':I.pct(a.rail800)}</b><span>${I18n.esc(I18n.t('ankara.of_residents_800_m_from_a_station'))}</span></div>
   <div><b>${a.bus300==null?'–':I.pct(a.bus300)}</b><span>${I18n.esc(I18n.t('ankara.of_residents_300_m_from_a_bus_stop'))}</span></div>
   <div><b>${nf(u.bus_stops)}</b><span>${I18n.esc(I18n.t('ankara.ego_bus_stops'))}</span></div>
   <div><b>${a.rail800_built!=null&&a.rail800_built!==a.rail800?I.pct(a.rail800_built):I.t('controls.unchanged')}</b><span>${I18n.esc(I18n.t('ankara.800_m_once_dikimevi_natoyolu_opens'))}</span></div></div>`;
  const g=Object.entries(D.dests).filter(([k])=>p.commute_built?.[k]!=null).map(([k,n])=>`${esc(n)} ${p.commute[k]} → ${p.commute_built[k]} min`);
  if(g.length)h+=`<p class="small">${I18n.esc(I18n.t('ankara.when_dikimevi_natoyolu_opens'))} <span class="est">${I18n.esc(I18n.t('atlas.tag.model'))}</span>: ${g.join(' · ')}</p>`;
  return h}
const ELORDER=['2009yerel','2010referandum','2011','2014yerel','2014cb','2015Haziran','2015Kasim','2017referandum','2018','2018cb','2019yerel','2023','2023cb1tur','2023cb2tur','2024yerel'];
function growthBlock(p){
  const pts=(p.vhist||[]).map((n,i)=>[EDATE[ELORDER[i]],n,ELORDER[i]]).filter(x=>x[1]);if(pts.length<3)return '';
  const vmax=Math.max(...pts.map(x=>x[1]),1);let best=null;
  for(let i=1;i<pts.length;i++){const a=pts[i-1][1],b=pts[i][1];if(a>=200){const g=b/a-1;if(!best||Math.abs(g)>Math.abs(best.g))best={g,a:pts[i-1][0],b:pts[i][0]}}}
  const yr=x=>Math.floor(x);const first=pts[0],last=pts[pts.length-1];
  const tot=first[1]>=200?Math.round(100*(last[1]/first[1]-1)):null;
  return `<h3>${I18n.esc(I18n.t('ankara.how_it_grew'))} <span class="est">${I18n.esc(I18n.t('ankara.ysk_voter_rolls'))}</span></h3>${lineChart([{n:I.t('atlas.el.voters'),c:'var(--acc)',pts:pts.map(([x,n,id])=>[x,n,id])}],{h:120,ymax:4*([100,250,500,750,1000,1250,2500,3750,5000,7500,10000,12500,25000,50000].find(st=>4*st>=vmax)||100000),ylab:v=>v>=1000?(v/1000).toFixed(v>=10000?0:1)+'k':String(v)})}
  <p class="small mute">${tot!=null?`${tot>0?'+':''}${tot}${I18n.esc(I18n.t('ankara.registered_voters_from'))} ${yr(first[0])} ${I18n.esc(I18n.t('ankara.to'))} ${yr(last[0])}. `:''}${best&&Math.abs(best.g)>=0.08?`${I18n.esc(I18n.t('ankara.biggest_change'))} ${best.g>0?'+':''}${Math.round(100*best.g)}${I18n.esc(I18n.t('ankara.between'))} ${yr(best.a)} ${I18n.esc(I18n.t('ankara.and'))} ${yr(best.b)}.`:'No sudden jumps.'}</p>`;
}
function landBlock(p){const l=p.land||{},z=p.hazard||{};
  return `<h3>${I18n.esc(I18n.t('ankara.land_heat_and_hazards'))} <span class="est">${I18n.esc(I18n.t('atlas.tag.measured'))}</span></h3><div class="kpis">
   <div><b>${l.elev_m==null?'–':nf(l.elev_m)+' m'}</b><span>${I18n.esc(I18n.t('atlas.prof.elev'))}</span></div>
   <div><b>${l.slope==null?'–':I.pct(l.slope,1)}</b><span>${I18n.esc(I18n.t('atlas.prof.slope'))}${l.relief_m!=null?` · ${nf(l.relief_m)} ${I18n.esc(I18n.t('ankara.m_between_low_and_high_ground'))}`:''}</span></div>
   <div><b>${l.heat==null?'–':(l.heat>0?'+':'')+I.n(l.heat,1)+' °C'}</b><span>${I18n.esc(I18n.t('ankara.summer_ground_temperature_vs_the_city_av'))}${l.lst_c!=null?` (${I.n(l.lst_c,0)} °C, ${l.heat_passes} ${I18n.esc(I18n.t('ankara.clear_landsat_passes'))}`:''}</span></div>
   <div><b>${z.road100==null?'–':z.road100+'%'}</b><span>${I18n.esc(I18n.t('ankara.of_residents_100_m_from_a_motorway_or_ma'))}</span></div>
   <div><b>${nf(z.flood_calls)}</b><span>${I18n.esc(I18n.t('ankara.fire_brigade_flood_callouts_since_2017'))}${z.flood_per1k!=null?` · ${I.n(z.flood_per1k,1)} ${I18n.esc(I18n.t('ankara.per_1_000_residents'))}`:''}</span></div>
   <div><b>${z.fault_km==null?'–':I.n(z.fault_km,1)+' km'}</b><span>${I18n.esc(I18n.t('ankara.to_the_nearest_mapped_active_fault'))}</span></div></div>
   <p class="small mute">${esc(I.t('terms.slope'))} · Copernicus DEM · Landsat 8/9 · ABB · MTA</p>`;
}
function walkBlock(p){const w=p.walk;if(!w)return '';
  const names=['inter','every','ess','bus','flat'].map(k=>I.t('atlas.walk.'+k));
  return `<h3>${I18n.esc(I18n.t('atlas.prof.walk'))} <span class="est">${w.score} / 100</span></h3>${bars(names.map((n,i)=>[n,w.parts[i],w.parts[i]==null?'–':w.parts[i]]),100)}
   <p class="small mute">${esc(I.t('atlas.prof.walk_note',{city:'Ankara'}))} · OSM + Overture</p>`;
}
function simBlock(p){if(!p.similar?.length)return '';
  return `<h3>${I18n.esc(I18n.t('ankara.mahalle_like_this_one'))} <span class="est">${I18n.esc(I18n.t('ankara.similar_on_12_measures'))}</span></h3><ol class="sim" id="simlist">${p.similar.filter(id=>byId[id]).map(id=>{const q=byId[id].p;return `<li><button data-id="${esc(id)}">${esc(q.name)} <span class="mute small">${esc(q.district)}</span></button></li>`}).join('')}</ol>
   <p class="small mute">${I18n.esc(I18n.t('ankara.compared_on_density_building_age_renewal'))}</p>`;
}
function urbanBlock(p){const u=p.urban,a=p.access;
  let h=`<h3>${I18n.esc(I18n.t('atlas.prof.streets_bldgs'))} <span class="est">${I18n.esc(I18n.t('ankara.abb_osm'))}</span></h3><div class="kpis">
   <div><b>${nf(u.bldg)}</b><span>${I18n.esc(I18n.t('ankara.buildings_abb'))} ${u.bldg_km2==null?'–':nf(u.bldg_km2)} ${I18n.esc(I18n.t('atlas.explore.col_per_km2'))}</span></div>
   <div><b>${u.pre2007==null?'–':u.pre2007+'%'}</b><span>${I18n.esc(I18n.t('ankara.built_before_the_2007_earthquake_code'))}${u.code2018!=null?` · ${u.code2018}${I18n.esc(I18n.t('ankara.under_the_2018_code'))}`:''}</span></div>
   <div><b>${u.cover==null?'–':I.pct(u.cover,1)}</b><span>${I18n.esc(I18n.t('ankara.of_the_ground_covered_by_buildings'))}</span></div>
   <div><b>${u.fp_med==null?'–':nf(u.fp_med)+' m²'}</b><span>${I18n.esc(I18n.t('ankara.typical_building_footprint'))}</span></div>
   <div><b>${u.inter_km2==null?'–':nf(u.inter_km2)}</b><span>${I18n.esc(I18n.t('atlas.prof.inter_km2'))}</span></div>
   <div><b>${u.green_pct==null?'–':I.pct(u.green_pct,1)}</b><span>${I18n.esc(I18n.t('ankara.of_the_area_is_public_green_space'))}</span></div>
   <div><b>${u.green_pc==null?'–':nf(u.green_pc)+' m²'}</b><span>${I18n.esc(I18n.t('ankara.public_green_space_per_resident'))}</span></div></div>`;
  if(u.osm_done<70)h+=`<p class="small mute">${I18n.esc(I18n.t('ankara.osm_has_only'))} ${u.osm_done}${I18n.esc(I18n.t('ankara.of_the_buildings_abb_counts_here_so_foot'))}</p>`;
  if(p.pop2023>0&&a.ess800!=null)h+=`<h3>${I18n.esc(I18n.t('ankara.everyday_essentials_within_800_m'))} <span class="est">${I18n.esc(I18n.t('ankara.share_of_residents'))}</span></h3>${bars(Object.entries(ESS).map(([k,n])=>[n,a[k],a[k]+'%']),100,1)}`;
  const rows=Object.entries(POI_G).filter(([k])=>k!=='cafe').map(([k,n])=>[n,u.poi[k]??0,nf(u.poi[k])+(u.poi_near?.[k]!=null?` · ${nf(u.poi_near[k])} ≤500 m`:'')]);
  h+=`<h3>${I18n.esc(I18n.t('atlas.prof.amenities'))} <span class="est">${I18n.esc(I18n.t('ankara.osm_overture'))} ${nf(u.poi_total)} ${I18n.esc(I18n.t('ankara.points'))}${u.poi_div!=null?' · mix '+I.n(u.poi_div,2):''}</span></h3>${bars(rows,Math.max(1,...rows.map(r=>r[1])),0,'w')}<p class="small mute" style="margin:6px 0 0">${I18n.esc(I18n.t('ankara.first_number_inside_this_mahalle_s_offic'))}</p>`;
  return h}
function profile(p){
  if(!p._full){
    let h=`<p class="mute small">${esc(p.district)}</p><h2>${esc(p.name)}</h2>
    <div class="kpis">
     <div><b>${nf(p.pop2023)}</b><span>${I18n.esc(I18n.t('ankara.people_2023'))}</span></div>
     <div><b>${p.area_km2<10?I.n(p.area_km2,2):I.n(p.area_km2,1)}</b><span>${I18n.esc(I18n.t('ankara.km_in_area'))}</span></div>
     <div><b>${nf(p.density)}</b><span>${I18n.esc(I18n.t('atlas.prof.per_km2'))}</span></div>
    </div><p class="small mute" style="margin-top:12px">${I18n.esc(I18n.t('common.loading'))}</p>`;
    $('#profile').innerHTML=h;
    Directory.mount($('#profile'),'ankara',p);
    loadProfile(p.id).then(()=>{if(sel===p.id){profile(byId[p.id].p);window.AtlasDiscover?.update()}});
    return;
  }
  const arch=D.archetypes.map(a=>[a.name,p.arch[a.id]]).sort((a,b)=>b[1]-a[1]);
  const mix=[...Object.entries(MIX).map(([k,n])=>[n,p.mix[k]]),...(p.mix2?Object.entries(MIX2).map(([k,[n,c]])=>[n+(c==='low'?' ·  low conf.':''),p.mix2[k]]):[])].sort((a,b)=>b[1]-a[1]);
  const v=p.voters,vmax=Math.max(...Object.values(v).filter(Boolean),1);
  const el=p.el2024,cb=p.cb2023_r2;
  const kids=p.adult_share!=null&&p.adult_share>=45&&p.pop2023>=2000?100-p.adult_share:null;
  let h=`<p class="mute small">${esc(p.district)}</p><h2>${esc(p.name)}</h2>${I.lang==="en"&&p.vibe&&p.vibe.split(' ').length>=4?`<p class="vibe">${esc(p.vibe)}</p>`:''}${p.desc?`<p class="desc">${esc(A.description(p))}</p>`:''}
  <div class="row small" style="margin-top:8px"><span class="est">${esc(D.eras[p.era.split('/')[0]])}</span><span class="est">${I18n.esc(I18n.t('ankara.estimates'))} ${CONF[p.conf]||'–'}</span>${p.institutional?`<span class="est">${I18n.esc(I18n.t('ankara.institutional_population'))}</span>`:''}</div>
  <div class="kpis">
   <div><b>${nf(p.pop2023)}</b><span>${I18n.esc(I18n.t('ankara.people_2023'))}</span></div>
   <div><b>${p.area_km2<10?I.n(p.area_km2,2):I.n(p.area_km2,1)}</b><span>${I18n.esc(I18n.t('ankara.km_in_area'))}</span></div>
   <div><b>${nf(p.density)}</b><span>${I18n.esc(I18n.t('atlas.prof.per_km2'))}</span></div>
   <div><b>${p.age?'~'+Math.round(p.age.median):'–'}</b><span>${I18n.esc(I18n.t('ankara.median_age'))} <i class="estt">${I18n.esc(I18n.t('ankara.estimated'))}${AGEC[p.age?.conf]||''}</i></span></div>
   <div><b>${p.age?'~'+I.pct(p.age.p65):'–'}</b><span>${I18n.esc(I18n.t('ankara.aged_65'))} <i class="estt">${I18n.esc(I18n.t('ankara.estimated'))}${AGEC[p.age?.conf]||''}</i></span></div>
   <div><b>${p.growth_14_24==null?'–':(p.growth_14_24>0?'+':'')+p.growth_14_24+'%'}</b><span>${I18n.esc(I18n.t('ankara.voters_2014_2024'))}</span></div>
   <div><b>${kids==null?'–':I.pct(kids)}</b><span>${I18n.esc(I18n.t('ankara.under_18_proxy'))}</span></div>
   <div><b>${p.newcomers==null?'–':I.pct(p.newcomers)}</b><span>${I18n.esc(I18n.t('ankara.of_2024_voters_are_net_newcomers_since_2'))}</span></div>
  </div>
  <h3>${I18n.esc(I18n.t('ankara.building_heights'))} <span class="est">${p.est_src?.includes('osm')?'OSM':esc(I.t('atlas.tag.estimate'))}</span></h3>${sky(p)}
  <p class="small mute">${esc(p.era.split('/').map(k=>D.eras[k]).join(' · '))} · ${esc(I.t('terms.renew'))} — ${esc(I.t('terms.'+['none','some','major'][p.renewal]))} · ${esc(I.t('terms.wealth'))} ${I.n(p.ses)}/5</p>
  <h3>${I18n.esc(I18n.t('ankara.rail_and_commute'))} <span class="est">${I18n.esc(I18n.t('atlas.tag.model'))}</span></h3>
  <p class="small">${I18n.esc(I18n.t('ankara.nearest_station'))} <b>${esc(p.rail.nearest)}</b> ${chipsFor(p.rail.lines)} ${I18n.esc(I18n.t('ankara.typical_walk'))} ${I.dist(p.rail.median_m)} · ${p.rail.share800}${I18n.esc(I18n.t('ankara.of_the_area_within_800_m'))}</p>
  ${bars(Object.entries(D.dests).map(([k,n])=>[n,p.commute[k],I.mins(p.commute[k])]),90)}
  ${transitBlock(p)}
  ${walkBlock(p)}
  ${urbanBlock(p)}
  ${landBlock(p)}
  <h3>${I18n.esc(I18n.t('atlas.grp.who'))} <span class="est">${I18n.esc(I18n.t('atlas.prof.pop_estimate'))}</span></h3>${bars(mix,100,3)}<p class="small mute" style="margin:6px 0 0">${I18n.esc(I18n.t('ankara.0_100_indices_not_percentages_degree_age'))}</p>
  <h3>${I18n.esc(I18n.t('ankara.archetype_scores'))} <span class="est">0–100</span></h3>${bars(arch,100,3)}
  <h3>${I18n.esc(I18n.t('ankara.housing_cost'))} <span class="est">${I18n.esc(I18n.t('atlas.tag.model'))}</span></h3>
  ${p.rent_m2?`<div class="kpis"><div><b>${I.cur(p.rent_m2,'TRY')}</b><span>${I18n.esc(I18n.t('ankara.rent_per_m_month'))}</span></div><div><b>${I.cur(p.rent_m2*100,'TRY')}</b><span>${I18n.esc(I18n.t('ankara.100_m_flat_month'))}</span></div><div><b>${I.cur(p.sale_m2,'TRY')}</b><span>${I18n.esc(I18n.t('ankara.sale_per_m'))}</span></div><div><b>₺${(p.sale_m2*100/1e6).toFixed(1)}M</b><span>${I18n.esc(I18n.t('ankara.100_m_flat'))}</span></div></div>`:`<p class="mute small">${I18n.esc(I18n.t('ankara.no_meaningful_housing_market_here'))}</p>`}
  ${growthBlock(p)}
  ${simBlock(p)}
  <h3>${I18n.esc(I18n.t('atlas.grp.elections'))} <span class="est">${I18n.esc(I18n.t('atlas.tag.measured'))}</span></h3>`;
  if(el){const top=Object.entries(el.shares).slice(0,5);h+=`<p class="small">${I18n.esc(I18n.t('ankara.2024_district_mayor_turnout'))} ${I.pct(el.turnout)}</p><div class="bars">${top.map(([k,s])=>`<div class="bar"><span>${esc(k)}</span><span class="t"><i style="width:${s}%;background:${PARTY[k]||'#999'}"></i></span><em>${s.toFixed(1)}%</em></div>`).join('')}</div>`}
  if(cb){const k=cb.shares['Kemal Kılıçdaroğlu'];h+=`<p class="small" style="margin-top:12px">${I18n.esc(I18n.t('ankara.2023_presidential_runoff_turnout'))} ${I.pct(cb.turnout)}</p><div class="ramp" style="height:16px"><i style="flex:${100-k};background:#f2a900"></i><i style="flex:${k};background:#d7191c"></i></div><div class="rlab small"><span>Erdoğan ${(100-k).toFixed(1)}%</span><span>Kılıçdaroğlu ${k.toFixed(1)}%</span></div>`}
  if(!el&&!cb)h+=`<p class="mute small">${I18n.esc(I18n.t('ankara.no_ballot_box_data_matched'))}</p>`;
  const pp=p.pol;if(pp.swing_19_24!=null||pp.enp23!=null)h+=`<div class="kpis"><div><b>${pp.swing_19_24==null?'–':(pp.swing_19_24>0?'+':'')+I.n(pp.swing_19_24,1)+' pp'}</b><span>${I18n.esc(I18n.t('ankara.akp_mhp_bbp_swing_district_mayor_2019_24'))}</span></div><div><b>${pp.enp23==null?'–':I.n(pp.enp23,2)}</b><span>${I18n.esc(I18n.t('ankara.effective_number_of_parties_2023'))}</span></div></div>`;
  h+=EL?`<div id="polhist">${polHistory(p)}</div>`:`<details class="el" id="elhist-det"><summary>${I18n.esc(I18n.t('ankara.loading_the_2009_2024_vote_history'))}</summary><div id="polhist"><p class="mute small">${I18n.esc(I18n.t('common.loading'))}</p></div></details>`;
  h+=`<div class="row" style="margin-top:18px"><button id="toA">${I18n.esc(I18n.t('atlas.action.compare_a'))}</button><button id="toB">${I18n.esc(I18n.t('atlas.action.compare_b'))}</button><a class="lab-link adv-only" href="../ui/lab.html?city=ankara&unit=${encodeURIComponent(p.id)}">↗ ${I18n.esc(I18n.t('common.mode.open_lab'))}</a></div>`;
  $('#profile').innerHTML=h;
  Directory.mount($('#profile'),'ankara',p);
  const elDet=$('#elhist-det');
  if(elDet)elDet.ontoggle=()=>{if(!elDet.open)return;elDet.ontoggle=null;loadEl().then(()=>{if(sel===p.id&&$('#polhist'))$('#polhist').innerHTML=polHistory(p)}).catch(()=>{if($('#polhist'))$('#polhist').innerHTML=`<p class="mute small">${I18n.esc(I18n.t('ankara.could_not_load_the_vote_history'))}</p>`})};
  if($('#simlist'))$('#simlist').onclick=e=>{const b=e.target.closest('button');if(b)select(b.dataset.id,true)};
  $('#toA').onclick=()=>{cmp[0]=p.id;tab('compare')};$('#toB').onclick=()=>{cmp[1]=p.id;tab('compare')};
}
function select(id,zoom,quiet,stay){
  sel=id;const f=byId[id];if(!f)return;A.syncUrl({id});lay.setStyle(style);legend();profile(f.p);if(!stay)tab('profile');else if(xv==='scatter')drawScatter();
  const el=$('#explore .lab-link');if(el)el.href=`../ui/lab.html?city=ankara&unit=${encodeURIComponent(id)}${cmp[1]&&cmp[1]!==id?'&cmp='+encodeURIComponent(cmp[1]):(cmp[0]&&cmp[0]!==id?'&cmp='+encodeURIComponent(cmp[0]):'')}`;
  if(zoom){map.fitBounds(f.layer.getBounds(),{maxZoom:14,padding:[30,30]})}
  if(!quiet&&innerWidth<=900)$('aside').scrollIntoView({behavior:'smooth'});
  window.AtlasDiscover?.update();
}

// ------------------------------------------------ match
const CRIT=[
 ['rail',I.t('controls.match.rail'),p=>p.rail.share800/100*.7+p.rail.share1500/100*.3],
 ['commute',I.t('controls.match.commute'),(p,d)=>1-clip((p.commute[d]-12)/70)],
 ['lively',I.t('controls.match.lively'),p=>clip(Math.log10(Math.max(p.density,10))/4.5)],
 ['quiet',I.t('controls.match.quiet'),p=>1-clip(Math.log10(Math.max(p.density,10))/4.5)],
 ['young',I.t('controls.match.young'),p=>clip((p.mix.young_pros+p.mix.students*.5)/100)],
 ['families',I.t('controls.match.families'),p=>p.mix.families_kids/100],
 ['affluent',I.t('controls.match.affluent'),p=>p.mix.affluent/100],
 ['cheap',I.t('controls.match.cheap'),p=>p.rent_m2?1-clip((p.rent_m2-180)/360):0],
 ['new',I.t('controls.match.new'),p=>{const e=p.era.split('/');return e[0]in{S:1,T:1,V:1}?1:e.includes('U')||e.includes('S')?.6:e[0]==='K'?.45:.1}],
 ['low',I.t('controls.match.low'),p=>1-clip((p.floors.typ-2)/12)],
 ['high',I.t('controls.match.high'),p=>clip((p.floors.max-4)/26)],
 ['center',I.t('controls.match.center'),p=>1-clip(p.dist_kizilay_km/18)],
];
const PRESETS={
 'Car-free 20s–30s':{rail:3,commute:3,lively:2,young:3,cheap:1,center:2,dest:'kizilay'},
 'Young family':{families:3,new:2,quiet:1,cheap:1,rail:1,dest:'sogutozu'},
 'Student on a budget':{cheap:3,young:2,rail:2,commute:3,dest:'odtu'},
 'Quiet and green':{quiet:3,low:2,affluent:1,dest:'kizilay'},
 'Tower life':{high:3,new:3,affluent:1,rail:1,dest:'sogutozu'},
};
let W={rail:3,commute:3,lively:2,young:3,cheap:1,center:2},mDest='kizilay',mMaxRent=0,mMinPop=2000;
function runMatch(){
  const tot=Object.values(W).reduce((a,b)=>a+b,0)||1;matchScore={};
  for(const f of F){const p=f.p;if((p.pop2023||0)<mMinPop||p.osb||p.institutional)continue;if(mMaxRent&&p.rent_m2&&p.rent_m2>mMaxRent)continue;
    let s=0;for(const [k,,fn] of CRIT)if(W[k])s+=W[k]*fn(p,mDest);matchScore[p.id]=100*s/tot}
  const top=Object.entries(matchScore).sort((a,b)=>b[1]-a[1]).slice(0,15);
  $('#mlist').innerHTML=top.map(([id,s],i)=>{const p=byId[id].p;return `<li><button data-id="${esc(id)}"><b>${i+1}</b><span>${esc(p.name)} <span class="mute small">${esc(p.district)}</span></span><span>${Math.round(s)}</span></button></li>`}).join('');
  if(cur.id==='match'){computeBreaks();lay.setStyle(style);legend()}
}
function buildMatch(){
  $('#match').innerHTML=`<h2>${I18n.esc(I18n.t('ankara.rank_every_mahalle_against_what_you_want'))}</h2><p class="mute small">${I18n.esc(I18n.t('ankara.set_how_much_each_thing_matters_0_3_the_'))}</p>
  <div class="row" id="pres">${Object.keys(PRESETS).map((k,i)=>`<button data-preset="${esc(k)}">${esc(I.t("controls.preset."+i))}</button>`).join('')}</div>
  <div id="sls" style="margin-top:12px">${CRIT.map(([k,l])=>`<div class="sl"><label for="w_${k}">${esc(l)}${k==='commute'?` <select id="mdest" aria-label="${I18n.esc(I18n.t('ankara.destination'))}">${Object.entries(D.dests).map(([d,n])=>`<option value="${d}">${esc(n)}</option>`).join('')}</select>`:''}</label><input type="range" min="0" max="3" step="1" id="w_${k}" value="${W[k]||0}"><b id="o_${k}">${W[k]||0}</b></div>`).join('')}</div>
  <div class="row" style="margin-top:8px"><label class="small">${I18n.esc(I18n.t('ankara.max_rent_m'))} <input type="number" id="mrent" min="0" step="10" placeholder="${I18n.esc(I18n.t('ankara.any'))}" style="width:110px"></label><label class="small">${I18n.esc(I18n.t('ankara.min_population'))} <input type="number" id="mpop" min="0" step="500" value="2000" style="width:110px"></label></div>
  <h3>${I18n.esc(I18n.t('ankara.best_matches'))}</h3><ol class="lst" id="mlist"></ol>`;
  for(const [k] of CRIT)$('#w_'+k).oninput=e=>{W[k]=+e.target.value;$('#o_'+k).textContent=e.target.value;runMatch()};
  $('#mdest').onchange=e=>{mDest=e.target.value;runMatch()};
  $('#mrent').oninput=e=>{mMaxRent=+e.target.value||0;runMatch()};
  $('#mpop').oninput=e=>{mMinPop=+e.target.value||0;runMatch()};
  $('#pres').onclick=e=>{const b=e.target.closest('button');if(!b)return;const P=PRESETS[b.dataset.preset];W={};for(const k in P)if(k!=='dest')W[k]=P[k];mDest=P.dest;$('#mdest').value=mDest;for(const [k] of CRIT){$('#w_'+k).value=W[k]||0;$('#o_'+k).textContent=W[k]||0}runMatch()};
  $('#mlist').onclick=e=>{const b=e.target.closest('button');if(b)select(b.dataset.id,true)};
}

// ------------------------------------------------ compare
const cmp=[null,null];
function buildCompare(){
  if(!metricsLoaded){$('#compare').innerHTML=`<p class="mute">${I18n.esc(I18n.t('common.loading'))}</p>`;loadMetrics().then(()=>{if(!$('#compare').hidden)buildCompare()});return}
  const opt=F.slice().sort((a,b)=>a.p.name.localeCompare(b.p.name,'tr')).map(f=>`<option value="${esc(f.p.id)}">${esc(f.p.name)} · ${esc(f.p.district)}</option>`).join('');
  const [a,b]=cmp.map(id=>id&&byId[id]?.p);
  let h=`<h2>${I18n.esc(I18n.t('atlas.compare.title'))}</h2><div class="row" style="margin-top:10px"><select id="ca" aria-label="${I18n.esc(I18n.t('ankara.mahalle_a'))}"><option value="">${I18n.esc(I18n.t('atlas.compare.pick_a'))}</option>${opt}</select><select id="cb" aria-label="${I18n.esc(I18n.t('ankara.mahalle_b'))}"><option value="">${I18n.esc(I18n.t('atlas.compare.pick_b'))}</option>${opt}</select></div>`;
  if(a&&b){
    const rows=[[I.t('atlas.compare.row.pop'),p=>p.pop2023,nf,0],[I.t('atlas.compare.row.density'),p=>p.density,nf,0],[I.t('ankara.then_vs_now_voter_growth_2014_24'),p=>p.growth_14_24,v=>v==null?'–':I.pct(v),0],[I.t('ankara.under_18_share_proxy'),p=>p.adult_share&&p.adult_share>=45&&p.pop2023>=2000?100-p.adult_share:null,v=>v==null?'–':I.pct(v),0],
      [I.t('ankara.walk_to_nearest_station'),p=>p.rail.median_m,v=>nf(v)+' m',-1],[I.t('ankara.area_within_800_m_of_rail'),p=>p.rail.share800,v=>I.pct(v),1],
      [I.t('atlas.compare.row.rail800'),p=>p.access.rail800,v=>v==null?'–':I.pct(v),1],[I.t('atlas.compare.row.bus300'),p=>p.access.bus300,v=>v==null?'–':I.pct(v),1],[I.t('atlas.compare.row.ess800'),p=>p.access.ess800,v=>v==null?'–':I.pct(v),1],
      [I.t('ankara.buildings_from_before_the_2007_earthquak'),p=>p.urban.pre2007,v=>v==null?'–':I.pct(v),0],[I.t('atlas.compare.row.cover'),p=>p.urban.cover,v=>v==null?'–':I.pct(v),0],[I.t('atlas.compare.row.inter'),p=>p.urban.inter_km2,v=>v==null?'–':nf(v),0],[I.t('atlas.compare.row.green'),p=>p.urban.green_pc,v=>v==null?'–':nf(v)+' m²',1],[I.t('atlas.prof.amenities'),p=>p.urban.poi_total,nf,0],
      [I.t('ankara.2023_runoff_erdo_an'),p=>p.pol.erd['2023cb2tur'],v=>v==null?'–':I.pct(v,1),0],[I.t('ankara.akp_mhp_bbp_swing_district_mayor_2019_24'),p=>p.pol.swing_19_24,v=>v==null?'–':I.pp(v,1),0],[I.t('ankara.effective_number_of_parties_2023'),p=>p.pol.enp23,v=>v==null?'–':I.n(v,2),0],
      ...Object.entries(D.dests).map(([k,n])=>['→ '+n,p=>p.commute[k],v=>I.mins(v),-1]),
      [I.t('ankara.typical_floors_homes'),p=>p.floors.typ,v=>I.n(v),0],[I.t('controls.tallest'),p=>p.floors.max,v=>I.n(v),0],[I.t('ankara.wealth_level_1_5'),p=>p.ses,v=>I.n(v),0],[I.t('ankara.rent_per_m_late_2026'),p=>p.rent_m2,v=>v?I.cur(v,'TRY'):'–',-1],[I.t('ankara.sale_price_per_m'),p=>p.sale_m2,v=>v?I.cur(v,'TRY'):'–',-1],
      ...Object.entries(MIX).map(([k,n])=>[n,p=>p.mix[k],v=>I.n(v),0]),...Object.entries(MIX2).map(([k,[n]])=>[n,p=>p.mix2?.[k]??null,v=>v??'–',0]),
      ...D.archetypes.map(x=>[x.name,p=>p.arch[x.id],v=>I.n(v),0])];
    h+=`<table class="cmp" style="margin-top:12px"><tr><th></th><th>${esc(a.name)}</th><th>${esc(b.name)}</th></tr>${rows.map(([l,g,fm,dir])=>{const va=g(a),vb=g(b);let ca='',cb='';if(dir&&va!=null&&vb!=null&&va!==vb){const aw=dir>0?va>vb:va<vb;ca=aw?'win':'';cb=aw?'':'win'}return `<tr><td>${esc(l)}</td><td class="${ca}">${esc(fm(va))}</td><td class="${cb}">${esc(fm(vb))}</td></tr>`}).join('')}
    <tr><td>${I18n.esc(I18n.t('ankara.era'))}</td><td>${esc(D.eras[a.era.split('/')[0]])}</td><td>${esc(D.eras[b.era.split('/')[0]])}</td></tr><tr><td>${I18n.esc(I18n.t('ankara.vibe'))}</td><td>${esc(I.lang==='en'?a.vibe:A.description(a))}</td><td>${esc(I.lang==='en'?b.vibe:A.description(b))}</td></tr></table><p class="small mute">${I18n.esc(I18n.t('ankara.red_marks_the_better_value_where'))} "better" is obvious (shorter trips, closer rail, cheaper rent).</p>`;
  } else h+=`<p class="mute">${esc(I.t('controls.compare'))}</p>`;
  $('#compare').innerHTML=h;
  $('#ca').value=cmp[0]||'';$('#cb').value=cmp[1]||'';
  $('#ca').onchange=e=>{cmp[0]=e.target.value;buildCompare()};$('#cb').onchange=e=>{cmp[1]=e.target.value;buildCompare()};
}

// ------------------------------------------------ archetypes
function buildArch(){
  if(!metricsLoaded){$('#arch').innerHTML=`<p class="mute">${I18n.esc(I18n.t('common.loading'))}</p>`;loadMetrics().then(()=>{if(!$('#arch').hidden)buildArch()});return}
  $('#arch').innerHTML=`<h2>${I18n.esc(I18n.t('ankara.16_urban_archetypes'))}</h2><p class="mute small">${I18n.esc(I18n.t('ankara.every_mahalle_gets_a_0_100_score_on_each'))}</p>`+D.archetypes.map((a,i)=>{
    const top=F.filter(f=>!f.p.osb).sort((x,y)=>y.p.arch[a.id]-x.p.arch[a.id]).slice(0,5).map(f=>f.p.name).join(', ');
    return `<h3><button data-a="${a.id}"><span style="color:${ARCHC[i]}" aria-hidden="true">●</span>${esc(a.name)}</button></h3><p class="small" style="margin:0">${esc(a.desc)}</p><p class="small mute" style="margin:2px 0 0">${I18n.esc(I18n.t('ankara.top'))} ${esc(top)}</p>`}).join('');
  $('#arch').onclick=e=>{const b=e.target.closest('button[data-a]');if(b)setLayer('arch',b.dataset.a)};
}

// ------------------------------------------------ explore
const DCOL={'Çankaya':'#e4002b','Altındağ':'#6b4226','Keçiören':'#f2a900','Mamak':'#7b3fa0','Yenimahalle':'#008080','Etimesgut':'#3d5a80','Sincan':'#9bc53d','Pursaklar':'#c7522a','Gölbaşı':'#8a8a8a'};
let STL=[],MET=null,xv='scatter',X={x:'density',y:'erd|2023cb2tur',logx:true,logy:false,size:true,minpop:1000,rk:'resrail',dm:'resrail'};
function metrics(){if(MET)return MET;MET=[];for(const L of LAYERS){if(L.cat||L.id==='match')continue;
  if(L.sub)for(const [k,n] of L.sub())MET.push({id:L.id+'|'+k,label:L.label+': '+n,grp:L.grp,v:f=>L.v(f,k),fmt:L.fmt,L,k});
  else MET.push({id:L.id,label:L.label,grp:L.grp,v:f=>L.v(f),fmt:L.fmt,L,k:null})}return MET}
const metOf=id=>metrics().find(m=>m.id===id);
function metSelect(id,val){const g=[...new Set(metrics().map(m=>m.grp))];return `<select id="${id}">${g.map(G=>`<optgroup label="${esc(G)}">${metrics().filter(m=>m.grp===G).map(m=>`<option value="${esc(m.id)}"${m.id===val?' selected':''}>${esc(m.label)}</option>`).join('')}</optgroup>`).join('')}</select>`}
function rankArr(a){const o=a.map((v,i)=>[v,i]).sort((x,y)=>x[0]-y[0]);const r=new Array(a.length);for(let i=0;i<o.length;){let j=i;while(j+1<o.length&&o[j+1][0]===o[i][0])j++;for(let k=i;k<=j;k++)r[o[k][1]]=(i+j)/2;i=j+1}return r}
function pearson(x,y){const n=x.length;if(n<3)return null;const mx=x.reduce((a,b)=>a+b)/n,my=y.reduce((a,b)=>a+b)/n;let sxy=0,sxx=0,syy=0;for(let i=0;i<n;i++){const a=x[i]-mx,b=y[i]-my;sxy+=a*b;sxx+=a*a;syy+=b*b}return sxx&&syy?sxy/Math.sqrt(sxx*syy):null}
function wmean(rows,vf,wf){let s=0,w=0;for(const p of rows){const v=vf(p),ww=wf(p);if(v!=null&&isFinite(v)&&ww>0){s+=v*ww;w+=ww}}return w?s/w:null}
function drawScatter(){
  const mx=metOf(X.x),my=metOf(X.y);if(!mx||!my)return;
  const pts=F.map(f=>f.p).filter(p=>(p.pop2023||0)>=X.minpop).map(p=>[mx.v(p),my.v(p),p]).filter(([a,b])=>a!=null&&b!=null&&isFinite(a)&&isFinite(b)&&(!X.logx||a>0)&&(!X.logy||b>0));
  const W=380,H=340,L=46,R=10,T=10,B=34;
  if(pts.length<3){$('#scat').innerHTML=`<p class="mute">${I18n.esc(I18n.t('ankara.too_few_mahalle_have_both_values'))}</p>`;return}
  const tx=v=>X.logx?Math.log10(v):v,ty=v=>X.logy?Math.log10(v):v;
  const xs=pts.map(p=>tx(p[0])),ys=pts.map(p=>ty(p[1]));
  const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  const sx=v=>L+(x1>x0?(v-x0)/(x1-x0):.5)*(W-L-R),sy=v=>T+(1-(y1>y0?(v-y0)/(y1-y0):.5))*(H-T-B);
  const pm=Math.max(...pts.map(p=>p[2].pop2023||0),1);
  const inv=(v,lg)=>lg?10**v:v;
  let g='';for(const k of [0,.5,1]){const vx=x0+k*(x1-x0),vy=y0+k*(y1-y0);
    g+=`<line x1="${sx(vx)}" x2="${sx(vx)}" y1="${T}" y2="${H-B}" stroke="var(--line)"/><text x="${sx(vx)}" y="${H-B+14}" text-anchor="${k?k<1?'middle':'end':'start'}">${esc(mx.fmt(inv(vx,X.logx)))}</text>`;
    g+=`<line x1="${L}" x2="${W-R}" y1="${sy(vy)}" y2="${sy(vy)}" stroke="var(--line)"/><text x="${L-4}" y="${sy(vy)+4}" text-anchor="end">${esc(my.fmt(inv(vy,X.logy)))}</text>`}
  const order=pts.map((p,i)=>i).sort((a,b)=>(pts[b][2].pop2023||0)-(pts[a][2].pop2023||0));
  for(const i of order){const [a,b,p]=pts[i];const r=X.size?2+7*Math.sqrt((p.pop2023||0)/pm):3.2;const on=p.id===sel;
    g+=`<circle data-id="${esc(p.id)}" cx="${sx(xs[i]).toFixed(1)}" cy="${sy(ys[i]).toFixed(1)}" r="${on?r+3:r}" fill="${DCOL[p.district]||'#999'}" fill-opacity="${on?1:.6}" stroke="${on?'var(--ink)':'var(--bg)'}" stroke-width="${on?2:.6}"><title>${esc(p.name)} · ${esc(p.district)}
${esc(mx.label)}: ${esc(mx.fmt(a))}
${esc(my.label)}: ${esc(my.fmt(b))}</title></circle>`}
  g+=`<text x="${(L+W-R)/2}" y="${H-2}" text-anchor="middle">${esc(mx.label)}${X.logx?' (log)':''} →</text>`;
  const r=pearson(xs,ys),rho=pearson(rankArr(xs),rankArr(ys));
  $('#scat').innerHTML=`<p class="stat"><b>n = ${pts.length}</b> mahalle · Pearson r = <b>${r==null?'–':r.toFixed(2)}</b> (R² ${r==null?'–':(r*r).toFixed(2)}) · Spearman ρ = <b>${rho==null?'–':rho.toFixed(2)}</b>${X.logx||X.logy?esc(I.t('atlas.explore.stats_log')):''}</p>
  <svg class="sc" viewBox="0 0 ${W} ${H}" role="img" aria-label="${I18n.esc(I18n.t('ankara.scatter_plot_of'))} ${esc(my.label)} ${I18n.esc(I18n.t('ankara.against'))} ${esc(mx.label)}">${g}</svg>
  <p class="small mute" style="margin:2px 0">↑ ${esc(my.label)}${X.logy?' (log)':''}. Tap a dot to open that mahalle; dot size = population.</p>
  <div class="leg">${Object.entries(DCOL).map(([d,c])=>`<span><i style="background:${c};height:9px;width:9px;border-radius:50%"></i>${esc(d)}</span>`).join('')}</div>`;
  $('#scat svg').onclick=e=>{const c=e.target.closest('circle[data-id]');if(c)select(c.dataset.id,true,true,true)};
}
function buildExplore(){
  if(!metricsLoaded){$('#explore').innerHTML=`<p class="mute">${I18n.esc(I18n.t('common.loading'))}</p>`;loadMetrics().then(()=>{if(!$('#explore').hidden)buildExplore()});return}
  const views=[['scatter',I.t('atlas.explore.scatter')],['rank',I.t('atlas.explore.rank')],['dist',I.t('atlas.overlay.districts')],['stations',I.t('controls.stations')],['dl',I.t('atlas.explore.dl')]];
  const labHref=`../ui/lab.html?city=ankara${sel?'&unit='+encodeURIComponent(sel):''}${cmp[1]&&cmp[1]!==sel?'&cmp='+encodeURIComponent(cmp[1]):(cmp[0]&&cmp[0]!==sel?'&cmp='+encodeURIComponent(cmp[0]):'')}`;
  let h=`<h2>${I18n.esc(I18n.t('atlas.explore.title'))}</h2><p><a class="lab-link" href="${labHref}">↗ ${I18n.esc(I18n.t('atlas.explore.title'))} · ${I18n.esc(I18n.t('atlas.header.all_cities'))}</a></p><div class="sub">${views.map(([k,n])=>`<button data-xv="${k}" class="${xv===k?'on':''}">${n}</button>`).join('')}</div>`;
  if(xv==='scatter'){
    h+=`<div class="ctl2"><label for="sx">${I18n.esc(I18n.t('atlas.explore.x'))}</label>${metSelect('sx',X.x)}<label for="sy">${I18n.esc(I18n.t('atlas.explore.y'))}</label>${metSelect('sy',X.y)}</div>
    <div class="row small" style="margin-top:8px"><label><input type="checkbox" id="lx"${X.logx?' checked':''}> ${I18n.esc(I18n.t('atlas.explore.log_x'))}</label><label><input type="checkbox" id="ly"${X.logy?' checked':''}> ${I18n.esc(I18n.t('atlas.explore.log_y'))}</label><label><input type="checkbox" id="sz"${X.size?' checked':''}> ${I18n.esc(I18n.t('atlas.explore.size_pop'))}</label><label>${I18n.esc(I18n.t('atlas.explore.min_pop'))} <input type="number" id="mp" value="${X.minpop}" min="0" step="500" style="width:90px;min-height:34px"></label></div>
    <div id="scat"></div>
    <p class="small mute">${I18n.esc(I18n.t('ankara.some_pairs_to_try_density_vs_erdo_an_run'))}</p>`;
  } else if(xv==='rank'){
    h+=`<div class="ctl2"><label for="rk">${I18n.esc(I18n.t('atlas.explore.rank_by'))}</label>${metSelect('rk',X.rk)}</div><div class="row small" style="margin-top:8px"><label>${I18n.esc(I18n.t('atlas.explore.min_pop'))} <input type="number" id="mp" value="${X.minpop}" min="0" step="500" style="width:90px;min-height:34px"></label><button id="paint">${I18n.esc(I18n.t('atlas.explore.show_map'))}</button></div><div id="rkout"></div>`;
  } else if(xv==='dist'){
    h+=`<div class="ctl2"><label for="dm">${I18n.esc(I18n.t('atlas.explore.metric'))}</label>${metSelect('dm',X.dm)}</div><div id="dout"></div>`;
  } else if(xv==='stations'){
    const S=D.stations.slice().sort((a,b)=>b.p800-a.p800),lp=Object.entries(D.lines_pop).sort((a,b)=>b[1]-a[1]),lm=Math.max(...lp.map(x=>x[1]));
    const lname=id=>D.rail.find(r=>r.id===id)?.name||id;
    h+=`<div class="kpis"><div><b>${I.pct(D.cover.open)}</b><span>${I18n.esc(I18n.t('ankara.of_residents_live_800_m_from_a_running_s'))}</span></div><div><b>${I.pct(D.cover.built)}</b><span>${I18n.esc(I18n.t('ankara.once_dikimevi_natoyolu_opens_201'))}</span></div><div><b>${I.pct(D.cover.bus300)}</b><span>${I18n.esc(I18n.t('ankara.live_300_m_from_a_bus_stop'))}</span></div><div><b>${S.length}</b><span>${I18n.esc(I18n.t('ankara.stations_interchanges_counted_once'))}</span></div></div>
    <h3>${I18n.esc(I18n.t('ankara.residents_within_800_m_by_line'))} <span class="est">${I18n.esc(I18n.t('ankara.osm_t_i_k'))}</span></h3>${bars(lp.map(([id,n])=>[lname(id),n,nf(n)]),lm,0,'w')}
    <h3>${I18n.esc(I18n.t('ankara.every_station'))} <span class="est">${I18n.esc(I18n.t('ankara.residents_800_m_1_5_km'))}</span></h3><ol class="lst" id="stl">${S.map((s,i)=>`<li><button data-st="${i}"><b>${i+1}</b><span>${esc(s.n)} ${chipsFor(s.l)}${s.s!=='open'?` <span class="est">${I18n.esc(I18n.t('ankara.under_construction'))}</span>`:''}<br><span class="mute small">${esc(byId[s.m]?.p.name||'')}</span></span><span>${nf(s.p800)}<br><span class="mute small">${nf(s.p1500)}</span></span></button></li>`).join('')}</ol>`;
    STL=S;
  } else {
    h+=`<p>${esc(I.t('controls.reuse'))} OSM · ODbL / YSK · CC BY-SA 4.0 / Overture · CDLA-Permissive-2.0</p>
    <div class="row"><button id="dcsv">${I18n.esc(I18n.t('atlas.explore.dl_csv'))}</button><button id="dgeo">${I18n.esc(I18n.t('atlas.explore.dl_geo'))}</button></div>
    <ul class="small"><li><a href="../atlas.json">atlas.json</a> · ${esc(I.t('controls.all'))}</li><li><a href="../elections.json">elections.json</a> · ${esc(I.t('controls.votes'))}</li><li>${esc(I.t('controls.pipeline'))} <a href="https://github.com/Torehan06/neighborhood-atlas">github.com/Torehan06/neighborhood-atlas</a></li></ul>`;
  }
  $('#explore').innerHTML=h;
  $('#explore .sub').onclick=e=>{const b=e.target.closest('button[data-xv]');if(b){xv=b.dataset.xv;buildExplore()}};
  const on=(id,ev,fn)=>{const el=$('#'+id);if(el)el[ev]=fn};
  on('mp','oninput',e=>{X.minpop=+e.target.value||0;xv==='scatter'?drawScatter():drawRank()});
  if(xv==='scatter'){on('sx','onchange',e=>{X.x=e.target.value;drawScatter()});on('sy','onchange',e=>{X.y=e.target.value;drawScatter()});
    on('lx','onchange',e=>{X.logx=e.target.checked;drawScatter()});on('ly','onchange',e=>{X.logy=e.target.checked;drawScatter()});on('sz','onchange',e=>{X.size=e.target.checked;drawScatter()});drawScatter()}
  if(xv==='rank'){on('rk','onchange',e=>{X.rk=e.target.value;drawRank()});on('paint','onclick',()=>{const m=metOf(X.rk);setLayer(m.L.id,m.k)});drawRank()}
  if(xv==='dist'){on('dm','onchange',e=>{X.dm=e.target.value;drawDist()});drawDist()}
  if(xv==='stations')$('#stl').onclick=e=>{const b=e.target.closest('button[data-st]');if(!b)return;const s=STL[+b.dataset.st];if(s.m&&byId[s.m])select(s.m,false,true,true);map.setView([s.la,s.lo],15)};
  if(xv==='dl'){on('dcsv','onclick',dlCSV);on('dgeo','onclick',()=>fetch('../atlas.json').then(r=>r.json()).then(a=>dl('ankara-mahalle.geojson',JSON.stringify(a.mahalle),'application/geo+json')))}
}
function drawRank(){
  const m=metOf(X.rk);const rows=F.map(f=>f.p).filter(p=>(p.pop2023||0)>=X.minpop).map(p=>[m.v(p),p]).filter(([v])=>v!=null&&isFinite(v)).sort((a,b)=>b[0]-a[0]);
  const li=(arr,off)=>arr.map(([v,p],i)=>`<li><button data-id="${esc(p.id)}"><b>${off(i)}</b><span>${esc(p.name)} <span class="mute small">${esc(p.district)}</span></span><span>${esc(m.fmt(v))}</span></button></li>`).join('');
  const n=rows.length,k=Math.min(15,Math.floor(n/2));
  $('#rkout').innerHTML=`<p class="small mute">${n} ${I18n.esc(I18n.t('ankara.mahalle_have_a_value'))}</p><h3>${I18n.esc(I18n.t('atlas.explore.highest'))}</h3><ol class="lst">${li(rows.slice(0,k),i=>i+1)}</ol><h3>${I18n.esc(I18n.t('atlas.explore.lowest'))}</h3><ol class="lst">${li(rows.slice(-k).reverse(),i=>n-i)}</ol>`;
  $('#rkout').onclick=e=>{const b=e.target.closest('button[data-id]');if(b)select(b.dataset.id,true,true,true)};
}
function drawDist(){
  const m=metOf(X.dm);const pol=m.grp==='Politics';
  const wf=pol?(p=>p.voters?.['2024']||p.voters?.['2023']||0):(p=>p.pop2023||0);
  const ds=Object.keys(DCOL).map(d=>{const rows=F.map(f=>f.p).filter(p=>p.district===d);return [d,wmean(rows,m.v,wf),rows.reduce((a,p)=>a+(p.pop2023||0),0),rows.reduce((a,p)=>a+p.area_km2,0)]});
  const all=wmean(F.map(f=>f.p),m.v,wf);
  const vals=ds.map(x=>x[1]).filter(v=>v!=null);const mx=Math.max(...vals.map(Math.abs),1e-9);
  $('#dout').innerHTML=`<p class="small mute">${I18n.esc(I18n.t('ankara.each_district_s_mahalle_averaged_weighte'))} (${esc(I.t(pol?'atlas.explore.w_voters':'atlas.explore.w_pop'))}) · ${esc(I.t('atlas.legend.city_avg'))} <b>${all==null?'–':esc(m.fmt(all))}</b>.</p>${bars(ds.sort((a,b)=>(b[1]??-1e9)-(a[1]??-1e9)).map(([d,v])=>[d,v==null?0:Math.abs(v),v==null?'–':m.fmt(v)]),mx,0,'w')}
  <table class="cmp" style="margin-top:14px"><tr><th>${I18n.esc(I18n.t('atlas.group.District'))}</th><th>${I18n.esc(I18n.t('atlas.grp.people'))}</th><th>${I18n.esc(I18n.t('atlas.explore.col_km2'))}</th><th>${I18n.esc(I18n.t('atlas.explore.col_per_km2'))}</th></tr>${ds.sort((a,b)=>b[2]-a[2]).map(([d,,pop,ar])=>`<tr><td><span class="dot" style="background:${DCOL[d]}"></span>${esc(d)}</td><td>${nf(pop)}</td><td>${nf(ar)}</td><td>${nf(pop/ar)}</td></tr>`).join('')}</table>`;
}
function dl(name,text,type){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}
function dlCSV(){
  const flat=(o,pre='',out={})=>{for(const [k,v] of Object.entries(o)){const key=pre?pre+'.'+k:k;if(v&&typeof v==='object'&&!Array.isArray(v))flat(v,key,out);else out[key]=Array.isArray(v)?v.join('|'):v}return out};
  const rows=F.map(f=>flat(f.p));const cols=[...new Set(rows.flatMap(r=>Object.keys(r)))];
  const q=v=>v==null?'':/[",\n]/.test(String(v))?'"'+String(v).replace(/"/g,'""')+'"':String(v);
  dl('ankara-mahalle.csv','\ufeff'+[cols.join(','),...rows.map(r=>cols.map(c=>q(r[c])).join(','))].join('\n'),'text/csv');
}

function tab(t){for(const b of document.querySelectorAll('.tabs button'))b.classList.toggle('on',b.dataset.tab===t);for(const s of document.querySelectorAll('.pane'))s.hidden=s.id!==t;
  if(t==='compare')buildCompare();if(t==='match'){if(!metricsLoaded){$('#match').innerHTML=`<p class="mute">${I18n.esc(I18n.t('common.loading'))}</p>`;loadMetrics().then(()=>{buildMatch();runMatch();setLayer('match')})}else{if(!$('#sls'))buildMatch();runMatch();setLayer('match')}}if(t==='explore')buildExplore();if(t==='arch')buildArch()}
document.querySelector('.tabs').onclick=e=>{const b=e.target.closest('button');if(b)tab(b.dataset.tab)};

// ------------------------------------------------ init
load().then(data=>{
  D=data;
  for(const key of Object.keys(D.eras))D.eras[key]=(key==='T'?'TOKİ · ':'')+I.t('terms.'+key);
  for(const a of D.archetypes)for(const key of ['name','desc'])a[key]=I.t('ankara.arch.'+a.id+'.'+key);
  $('#built').textContent=I.t('ankara.built',{date:I.date(D.built,{dateStyle:'long',timeZone:'UTC'})});
  $('#load').remove();
  map=L.map('map',{zoomControl:false,zoomSnap:.25,preferCanvas:true,attributionControl:true}).setView([39.93,32.82],11);
  L.control.zoom({position:'topright'}).addTo(map);map.attributionControl.setPrefix('').addAttribution('© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> (ODbL) · Overture Maps · ABB Şeffaf Ankara · TÜİK · Copernicus DEM · Landsat (USGS) · YSK/turkiye-secim-haritasi');
  // Touch screens get no hover tooltips: iOS Safari treats a tap that opens or moves one as a "hover" and drops the click
  const HOVER=matchMedia('(hover: hover)').matches;
  lay=L.geoJSON(D.mahalle,{style,onEachFeature:(ft,l)=>{const p=ft.properties;F.push({p,layer:l});byId[p.id]={p,layer:l};
    if(HOVER)l.bindTooltip(()=>{const Ly=current();const v=Ly.cat?(Ly.cats().find(c=>c[0]===Ly.cat(p,cur.sub))?.[1]??Ly.cat(p,cur.sub)??'–'):(Ly.v(p,cur.sub)==null?'–':Ly.fmt(Ly.v(p,cur.sub)));return `<b>${esc(p.name)}</b> · ${esc(p.district)}<br>${esc(v)}`},{sticky:true});
    l.on('click',()=>select(p.id,false))}}).addTo(map);
  distGeo=L.geoJSON(D.districts,{style:{fill:false,color:T().ink,weight:2,opacity:.75},interactive:false});distL=L.layerGroup([distGeo,...D.districts.features.map(d=>L.marker([d.properties.lat,d.properties.lon],{interactive:false,icon:L.divIcon({className:'dlab',html:esc(d.properties.name),iconSize:null})}))]).addTo(map);
  railL=L.layerGroup(D.rail.flatMap(r=>{const ll=r.geometry?.length?r.geometry:[r.stations.map(s=>[s[1],s[2]])];const cs=L.polyline(ll,{color:T().casing,weight:6,opacity:.9,interactive:false});casings.push(cs);return [cs,L.polyline(ll,{color:r.color,weight:3.5,dashArray:r.status==='open'?null:'6 6',interactive:false}),...r.stations.map(s=>{const m=L.circleMarker([s[1],s[2]],{radius:3.5,color:r.color,weight:2,fillColor:'#fff',fillOpacity:1,interactive:HOVER});return HOVER?m.bindTooltip(`${esc(s[0])} · ${esc(r.name)}`):m})]})).addTo(map);
  map.fitBounds(L.featureGroup(F.filter(f=>f.p.density>3000).map(f=>f.layer)).getBounds(),{padding:[10,10]});
  $('#trail').onchange=e=>e.target.checked?railL.addTo(map):railL.remove();
  $('#tdist').onchange=e=>e.target.checked?distL.addTo(map):distL.remove();
  fillLayers=()=>{
  const layers=category?LAYERS.filter(l=>l.grp===category):LAYERS;
  $('#layer').innerHTML=[...new Set(layers.map(l=>l.grp))].map(g=>`<optgroup label="${esc(g)}">${LAYERS.filter(l=>l.grp===g).map(l=>`<option value="${l.id}">${esc(l.label)}</option>`).join('')}</optgroup>`).join('');
  }
  fillLayers();
  $('#layer').onchange=e=>{setLayer(e.target.value);if(e.target.value==='match')runMatch()};
  $('#sublayer').onchange=e=>setLayer(cur.id,e.target.value);
  $('#names').innerHTML=F.map(f=>`<option value="${esc(f.p.name)} · ${esc(f.p.district)}">`).join('');
  $('#q').onchange=e=>{const v=e.target.value.toLocaleLowerCase('tr');const f=F.find(f=>(f.p.name+' · '+f.p.district).toLocaleLowerCase('tr')===v)||F.find(f=>f.p.name.toLocaleLowerCase('tr').startsWith(v.split(' · ')[0]));if(f)select(f.p.id,true)};
  const tp=F.reduce((a,f)=>a+(f.p.pop2023||0),0);
  $('#sub').textContent=I.t('atlas.header.sub_millions',{n:F.length,pop:I.n(tp),country:I.region('TR')});
  const url=A.readUrl();
  applyLayer('density',null);
  if(url.layer&&url.layer!=='density'&&LAYERS.some(l=>l.id===url.layer))setLayer(url.layer,url.sub);
  const nc=byId[url.id]||F.find(f=>f.p.name==='Kızılay');if(nc)select(nc.p.id,!!byId[url.id],true);
  window.AtlasDiscover?.mount({
    slug:'ankara',
    cityName:()=>I.has('city.ankara')?I.t('city.ankara'):'Ankara',
    centreName:()=>'Kızılay',
    cityMeta:{rail:true,archetypes:D.archetypes,dests:D.dests,source:'TÜİK, YSK, ABB, EGO, OSM, Overture Maps'},
    getUnits:()=>F.map(f=>f.p),
    getSelected:()=>sel?byId[sel]?.p||null:null,
    hasUnit:id=>Boolean(byId[id]),
    getUnit:id=>byId[id]?.p||null,
    getLayerId:()=>cur?.id||'density',
    getLayerInfo:()=>{
      const L=current();
      const colors=R(L?.pol||L?.polE?POL:L?.div?(L.pal||DIV):SEQ);
      const values=L&&L.v?F.map(f=>L.v(f.p,cur.sub)).filter(v=>v!=null&&isFinite(v)):[];
      return {id:cur?.id||'density',colors,values,valueOf:p=>L?.v?L.v(p,cur.sub):null,fmt:v=>L?.fmt?L.fmt(v):I.n(v,1)};
    },
    selectUnit:(id,zoom)=>select(id,zoom),
    setLayer:(id,sub)=>setLayer(id,sub),
    isMetricsLoaded:()=>metricsLoaded,
    loadMetrics,
    getCompare:()=>cmp,
    setCompare:(a,b)=>{cmp[0]=a||null;cmp[1]=b||null},
    isCompareActive:()=>!$('#compare').hidden,
    formatDesc:p=>p.desc?A.description(p):'',
    kindOf:k=>I.has('atlas.kind.'+k)?I.t('atlas.kind.'+k):k,
    mountDirectory:(el,p)=>Directory.mount(el,'ankara',p),
    mountElections:(el,p)=>{
      el.innerHTML=`<p class="small mute">${esc(I.t('common.loading'))}</p>`;
      loadEl().then(()=>{if(sel===p.id)el.innerHTML=polHistory(p)}).catch(()=>{el.innerHTML=`<p class="mute small">${esc(I.t('ankara.could_not_load_the_vote_history'))}</p>`});
    },
    aboutHtml:()=>{const tmp=document.createElement('div');tmp.innerHTML=$('#about').innerHTML;tmp.querySelector('.about-foot')?.remove();return tmp.innerHTML},
    onEnterAdvanced:opts=>{legend();if(opts?.openCompare){tab('compare');return}if(sel&&byId[sel])profile(byId[sel].p);if(!$('#explore').hidden)buildExplore();if(!$('#compare').hidden)buildCompare()},
  });
  A.mountOnboarding($('#onboard'));
  chips=A.mountCategoryChips({host:$('#cats'),getGroups:()=>[...new Set(LAYERS.map(l=>l.grp))].map(label=>({id:label,label})),getActiveGroup:()=>category,
    onPick:g=>{category=g;fillLayers();if(g&&current().grp!==g)setLayer(LAYERS.find(l=>l.grp===g).id);else $('#layer').value=cur.id;chips.render();$('#layer').focus()}});
  A.mountCommandPalette({trigger:$('#cmdk-btn'),getGroups:()=>[
    {title:I.t('atlas.cmdk.grp.units'),defaultLimit:5,limit:10,items:F.map(({p})=>({id:p.id,label:p.name,meta:p.district,search:p.name+' '+p.district}))},
    {title:I.t('atlas.cmdk.grp.layers'),defaultLimit:5,limit:10,items:LAYERS.map(l=>({layer:l.id,label:l.label,meta:l.grp,search:l.label+' '+l.grp}))}
  ],onSelect:item=>item.layer?setLayer(item.layer):select(item.id,true)});
  A.mountShortcuts({btn:$('#kbd-btn'),rows:()=>[['/',I.t('atlas.search.short')],[']',I.t('atlas.kbd.next')],['[',I.t('atlas.kbd.prev')],['1–6',I.t('atlas.kbd.tabs')]],
    onAction:key=>{
      if(key==='['||key===']'){setLayer(LAYERS[(LAYERS.indexOf(current())+(key===']'?1:-1)+LAYERS.length)%LAYERS.length].id);return true}
      if(/^[1-6]$/.test(key)){tab(document.querySelectorAll('.tabs button')[+key-1].dataset.tab);return true}
      return false
    }});
}).catch(err=>{console.error(err.stack);const l=$('#load');if(l)l.textContent=I.t('atlas.error',{message:err.message})});
})();
