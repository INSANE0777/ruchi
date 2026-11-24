import sys; sys.path.insert(0, "src")
from orderorder.engine.locator import Candidate
from orderorder.engine.schemas import ScopeAssessment
from orderorder.engine.scope import assess_scope
from orderorder.engine.verdict import build_verdict
from orderorder.resolver import Resolution

# Stored text as the corpus actually holds it: margin letters and an OCR run-together.
STORED = ("Keeping in view the law laid down in the aforementioned three cases quoted supra we H A "
          "have no hesitation in holding that the First Additional Sessions Judge was right.")
cand = [Candidate(seq=4, printed_label="4", score=9.0, matched_terms=["hesitation"], body=STORED)]
CLAIM = "The Sessions Judge was right in the view he took."

class Stub:
    def __init__(self, a): self.a = a
    def invoke(self, p): return self.a

def run(label, **kw):
    base = dict(paragraph_label="4", support="full", confidence=0.9, dropped_conditions=[])
    base.update(kw)
    scope = assess_scope(CLAIM, cand, Stub(ScopeAssessment(**base)))
    res = Resolution(status="found", judgment_id=1, canonical_key="INSC:2015:1", method="alias")
    v = build_verdict("2015 INSC 1", CLAIM, res, scope=scope)
    print(f"{label:46s} grade={v.grade} support={v.support!r:14} model_said={scope.model_support!r:8} "
          f"match={scope.quote_match_type:10s} findings={[f.label for f in v.findings]}")

# A: model COPIES the stored text exactly -> verifies
run("A exact copy of stored text", quote="we H A have no hesitation in holding that the First Additional Sessions Judge was right")
# B: model silently CLEANS the OCR noise (margin letters removed) -> same sentence, true to the judgment
run("B same sentence, margin letters cleaned", quote="we have no hesitation in holding that the First Additional Sessions Judge was right")
# C: model supports the claim but quotes only 5 words
run("C right paragraph, 5-word quote", quote="was right in holding that")
# D: model says full support, returns no quote
run("D model says full, gives no quote", quote=None)
# E: model genuinely says the paragraph does NOT support it
run("E model genuinely says 'none'", support="none", quote=None)
