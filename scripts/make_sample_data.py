"""Generate SYNTHETIC FOIS-shaped data for testing the dashboard (not real FOIS data).

Usage: python scripts/make_sample_data.py fois_data.xlsx
"""
import numpy as np, pandas as pd, sys
rng=np.random.default_rng(7)
n=2683
stations=["ACTR","IPCP","JSPK","NINS","BSPX","NYG","RG","VSKP","PRDP","MGPV","MUAT","NMAG","PPGP","TSLJ","KRBO","TLHD","BRMP","JSG","RGDA","DKAE","SBPY","TLHR"]
cmdt=["COAL"]*14+["ORES"]*4+["IMCL"]*3+["SLAG"]+["CMT","FERT","CLNK","POL"]
rake={"COAL":["COAL","NCL","SCCL"],"ORES":["IOF","IRON ORE"],"IMCL":["IMCL"],"SLAG":["IS","GBFS"],"CMT":["CMT"],"FERT":["UREA"],"CLNK":["CLNK"],"POL":["POL"]}
cn=["UTCL","JSPL","NALCO","TSL","SAIL","NTPC","IMFA","ACC","AMBUJA","VEDL"]+[f"C{i:03d}" for i in range(40)]
dd=pd.to_datetime("2023-08-01")+pd.to_timedelta(rng.integers(0,890,n),unit="D")
c=rng.choice(cmdt,n); sup=np.where(rng.random(n)<0.55, rng.integers(40,60,n),0)
df=pd.DataFrame({"S NO":range(1,n+1),"DVSN":rng.choice(["KUR","SBP","WAT","CKP"],n),"STTN FROM":rng.choice(stations,n),
"STTN TO":rng.choice(stations,n),"CNSR":rng.choice(cn,n),"CNSG":rng.choice(cn,n,p=None),
"CMDT":c,"RAKE CMDT":[rng.choice(rake[x]) for x in c],"ODR NO":[f"ODR{100000+i}" for i in rng.integers(0,2400,n)],
"DEMAND DATE":dd.strftime("%d-%m-%y"),"DEMAND TIME":"10:00","REGN DATE":dd.strftime("%d-%m-%y"),
"INDENTED 8W":rng.integers(40,60,n),"UNTS":rng.integers(40,60,n),"SUPPLIED UNTS":sup,
"SUPPLIED TIME":[(d+pd.Timedelta(days=int(rng.integers(1,20)))).strftime("%d-%m-%y") if s>0 else "" for d,s in zip(dd,sup)],
"OTSG":rng.integers(0,60,n),"PRTY":rng.choice(["A","B","C","D"],n),"WAGON TYPE":rng.choice(["BOXN","BCN","BOBRN"],n),
"TRFC TYPE":"G","ZONE":"ECO","RAKE TYPE":"FULL","REMARKS":""})
# make UTCL ~ 120 rows
df.loc[rng.choice(n,120,replace=False),"CNSG"]="UTCL"
df.to_excel(sys.argv[1],index=False); print(df.shape)
