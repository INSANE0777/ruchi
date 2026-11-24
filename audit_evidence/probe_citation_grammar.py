import sys; sys.path.insert(0,"src")
from orderorder.citations.grammar import extract_citations
cases = {
 # (text, expected number of citations)
 "SCC std":            ("See Kesavananda Bharati v. State of Kerala, (1973) 4 SCC 225, para 316.", 1),
 "SCC no brackets":    ("Maneka Gandhi v. Union of India 1978 (1) SCC 248 held that", 1),
 "AIR SC":             ("Maneka Gandhi v. UOI, AIR 1978 SC 597.", 1),
 "AIR no court":       ("as held in AIR 1950 SC 27 (Gopalan)", 1),
 "SCR":                ("[1973] Supp. 1 SCR 1.", 1),
 "SCR vol":            ("(1950) SCR 88", 1),
 "SCALE":              ("(2019) 5 SCALE 12", 1),
 "INSC":               ("Arnesh Kumar v. State of Bihar, 2014 INSC 463.", 1),
 "neutral SC":         ("2023 SCC OnLine SC 1234", 1),
 "SCC Online DEL":     ("2022 SCC OnLine Del 4567", 1),
 "SCC (Cri)":          ("(2014) 8 SCC 273 : (2014) 3 SCC (Cri) 449", 2),
 "parallel cites":     ("AIR 2018 SC 1733 : (2018) 7 SCC 1", 2),
 "JT":                 ("1995 (1) JT 54", 1),
 "pinpoint range":     ("(2017) 10 SCC 1, paras 120-125", 1),
 "pinpoint 'at'":      ("(2017) 10 SCC 1 at 45", 1),
 "para with dot":      ("2020 INSC 100, para 9.5", 1),
 "Delhi HC DHC":       ("2023:DHC:4567", 1),
 "ILR":                ("ILR (1990) 2 Kar 1234", 1),
 "Crl LJ":             ("1999 Cri LJ 3003 (SC)", 1),
 "devanagari/noise":   ("The court in 2019 held that 5 SCC is a reporter and 12 of 2020 is a case no.", 0),
 "year-only false pos":("In 2014 INSC volumes were new; 463 was cited in 2015.", 0),
 "OCR spaced":         ("(2014) 8 S.C.C. 273", 1),
 "SCC dotted":         ("(2014) 8 S.C.C. 273", 1),
 "AIR dotted":         ("A.I.R. 1978 S.C. 597", 1),
 "2-line wrap":        ("(2014) 8\nSCC 273", 1),
 "Supp SCC":           ("1992 Supp (3) SCC 217", 1),
 "SC 1950s SCR":       ("1962 AIR 1 SC", 0),
}
bad=0
for k,(t,exp) in cases.items():
    got = extract_citations(t)
    ok = len(got)==exp
    bad += (not ok)
    print(f"{'OK ' if ok else 'XX '} {k:20s} expected {exp} got {len(got)}  {[c.raw for c in got]}")
print("mismatches:",bad,"of",len(cases))
