"""Builds docs/fever_supervisor_qa.pdf: answers to the supervisor's likely questions about FEVER's design,
in plain words and without experimental results (the reasons behind each choice, its costs and its limits).
The results are in docs/fever_supervisor_update.pdf.

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_supervisor_qa.py
"""
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fever_supervisor_qa.pdf"
FD = "/usr/share/fonts/truetype/liberation/"
for n, f in (("LS", "LiberationSerif-Regular.ttf"), ("LS-B", "LiberationSerif-Bold.ttf"),
             ("LS-I", "LiberationSerif-Italic.ttf"), ("LS-BI", "LiberationSerif-BoldItalic.ttf")):
    pdfmetrics.registerFont(TTFont(n, FD + f))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I", boldItalic="LS-BI")

S = {
    "title": ParagraphStyle("title", fontName="LS-B", fontSize=14, leading=18, alignment=1, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="LS-I", fontSize=10.5, leading=13, alignment=1, spaceAfter=10),
    "h": ParagraphStyle("h", fontName="LS-B", fontSize=12.5, leading=16, spaceBefore=12, spaceAfter=4,
                        keepWithNext=1),
    "q": ParagraphStyle("q", fontName="LS-B", fontSize=11, leading=14, spaceBefore=8, spaceAfter=3,
                        keepWithNext=1),
    "p": ParagraphStyle("p", fontName="LS", fontSize=11, leading=15, spaceAfter=4, alignment=4),
    "li": ParagraphStyle("li", fontName="LS", fontSize=11, leading=15, spaceAfter=2, leftIndent=14,
                         bulletIndent=4, alignment=4),
    "cell": ParagraphStyle("cell", fontName="LS", fontSize=9.5, leading=11.5),
    "cap": ParagraphStyle("cap", fontName="LS", fontSize=10, leading=12.5, alignment=1, spaceBefore=3,
                          spaceAfter=6),
}


def fix(t):
    return re.sub(r"(\d) (%|s\b|ms\b|GB\b|MB\b)", r"\1&nbsp;\2", t)


def P(t, s="p"):
    return Paragraph(fix(t), S[s])


def Q(t):
    return Paragraph(fix(t), S["q"])


def L(t):
    return Paragraph(fix(t), S["li"], bulletText="•")


def table(rows, widths, cap):
    t = Table([[Paragraph(fix(c), S["cell"]) for c in r] for r in rows], colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return [KeepTogether([P(cap, "cap"), t]), Spacer(1, 4)]


st = [P("FEVER: Answers to Design Questions", "title"),
      P("Why each part of FEVER is built the way it is, what it costs, and where it stops. "
        "Results are in the separate briefing.", "sub")]

# ---------------------------------------------------------------- 1
st += [P("1. The problem and the idea", "h"),
       Q("What problem does FEVER address?"),
       P("An OpenFlow switch keeps one rule per conversation in a small flow table, and deletes a rule after a "
         "short idle time. In a low-rate flow table overflow (LOFT) attack, a host opens many fake conversations "
         "and sends one small packet to each just before its idle time runs out. The fake rules never expire, "
         "the table fills, and new conversations of normal users are refused or slowed. Each attack flow sends "
         "very little, so defenses built for high-rate flooding do not see it."),
       Q("What does FEVER do, in two parts?"),
       L("<b>Detection.</b> The controllers C1, C2 and C3 train one shared detector together. Each keeps its "
         "own traffic records; only sums leave a controller."),
       L("<b>Response.</b> When the table is 70 % full, the controller deletes the rules the detector flags. A "
         "host that loses many rules in a short time, far more than the typical host, is blocked for good with "
         "a drop rule at the switch port where it enters. A second rule blocks a host that holds an unusually "
         "large part of a nearly full table.")]

# ---------------------------------------------------------------- 2
st += [P("2. The detector", "h"),
       Q("Why federated learning across controllers at all?"),
       P("Each controller sees only its own part of the network, and so only the attacks that happened there. "
         "A controller trained alone cannot recognise an attack it has never seen. Pooling all traffic records "
         "in one place would fix this, but operators often cannot share raw records (privacy, ownership, "
         "volume). Federated training lets every controller learn from the others' attacks without sending "
         "its records."),
       Q("Why lossless federated XGBoost, and not FedAvg?"),
       P("FedAvg, used by most federated SDN papers, trains a model at each controller and averages the "
         "models. Averaging works well when every controller sees similar data. Here they do not: each "
         "controller has seen different attacks. Under such uneven data the averaged model drifts away from "
         "what any single controller needs, and it is never the model one would get from all the data."),
       P("Histogram-based federated XGBoost works differently. To grow a tree, each controller adds up the "
         "gradient and Hessian of its rows into fixed bins of each feature and sends only these totals. The "
         "totals of all controllers are added, and the split is chosen from the sum. Because a sum of sums is "
         "the sum of all rows, the result is the same tree that XGBoost grows on the pooled rows. Nothing is "
         "averaged, so uneven data does no harm. This is why a controller can detect an attack that only "
         "another controller has seen."),
       Q("Is lossless federated XGBoost itself new?"),
       P("No. Histogram aggregation is how XGBoost already trains across machines, and XGBoost has a "
         "federated mode built on it. FEVER's contribution is not the training method but its use for LOFT "
         "across SDN controllers, the response built on it, and the testbed evaluation."),
       Q("Why a tree model and not a neural network or a linear model?"),
       L("<b>The data is a small table of counters.</b> Each rule is described by 17 numbers. Gradient-boosted "
         "trees are the standard strong choice for such data and need little tuning."),
       L("<b>LOFT is told apart by sharp cut-offs</b>, such as very few packets with long, regular gaps. A tree "
         "splits on such values directly; a linear model draws one straight boundary and cannot."),
       L("<b>It fits secure aggregation.</b> Training exchanges only sums, which can be masked."),
       L("<b>It runs inside the controller.</b> The trained trees are exported to a plain file and scored "
         "with NumPy, with no machine-learning library in the controller."),
       P("A neural network can also be trained from exact sums (full-batch gradients), and logistic regression "
         "and naive Bayes too. They are cheaper to train but, on this kind of data, usually weaker. Whether a "
         "smaller tree model is enough is a fair question; we tested it separately."),
       Q("How is the detector's threshold set?"),
       P("The detector gives each rule a score. The threshold is set so that a fixed small share (0.1 %) of "
         "normal rules in held-out normal traffic would be flagged. It is set once, before testing, and never "
         "on the test data.")]

# ---------------------------------------------------------------- 3
st += [P("3. The features", "h"),
       Q("Why these 17 features?"),
       P("An OpenFlow 1.3 controller sees, for each rule, only a packet count, a byte count, a duration and the "
         "match fields such as the source address. It never sees the packets. Every feature is built from "
         "these, from earlier polls and from the controller's own record of the rules it installed, and only "
         "from the past, so the detector can run live. They are grouped around how LOFT works:"),
       *table([["Group", "Features", "What it captures"],
               ["Rule (11)", "packets, bytes, duration, mean packet size, rate, time per packet, new packets since "
                "last poll, idle polls, share of active polls, mean and spread of the gaps",
                "a rule kept alive by tiny, evenly spaced packets"],
               ["Source host (3)", "rules the host holds, rules it added, share of its rules that are small",
                "one host holding many such rules"],
               ["Table (3)", "table occupancy, install rate, average packet interval of the table",
                "a table that is filling (after DMS-BTT's table features)"]],
              [26, 84, 56], "Table 1. FEVER's features."),
       Q("Why not the features other papers use?"),
       P("Most federated detection papers use packet-level feature sets such as CICFlowMeter or NSL-KDD: TCP "
         "flags, header lengths, per-packet gaps, the reverse direction, payload content. A controller cannot "
         "compute these without packet capture or port mirroring at every switch. The few that a controller "
         "can compute (duration, packet and byte counts, rate, mean size) are already among FEVER's rule "
         "features. Adding more columns would mostly recombine the same three counters."),
       Q("Was the feature set chosen by a search?"),
       P("No. It was designed from how the attack works, and then each group's value was measured by removing "
         "it. A tuned or automatically selected set might do better; that has not been tried.")]

# ---------------------------------------------------------------- 4
st += [P("4. Privacy and trust", "h"),
       Q("What does a controller reveal during training?"),
       P("Without protection, each controller's per-bin totals are seen by the others. With secure "
         "aggregation, each pair of controllers agrees on a key (X25519), and each controller adds to its totals "
         "random masks (from ChaCha20) that cancel when all controllers' totals are added. The aggregator learns "
         "only the sum over all controllers, which every controller needs anyway to choose the splits. The "
         "numbers are encoded as fixed-point integers, so the masked sum is exact."),
       Q("What are the limits?"),
       L("The sum over all controllers is revealed by design."),
       L("With three controllers, two that collude can subtract their own totals and learn the third's. More "
         "controllers make this harder."),
       L("The scheme assumes honest-but-curious parties. No differential privacy noise is added."),
       Q("What if one controller cheats?"),
       P("A controller can send false totals or train on flipped labels. Checks on the size of each "
         "controller's totals, and comparing what each controller's own data says, catch the crude forms. One "
         "case cannot be caught by any such check: a controller hiding an attack that only it has seen, because "
         "no other controller has data that contradicts it.")]

# ---------------------------------------------------------------- 5
st += [P("5. Cost and scale", "h"),
       Q("What does training cost, and why?"),
       P("For every node of every tree, each controller sends one total per feature, per bin, for both "
         "gradient and Hessian. Traffic therefore grows with the number of trees, their depth, the number of "
         "bins, the number of features and the number of controllers. Training happens only when the model is "
         "updated, not while the switch runs; scoring in the controller needs no communication."),
       Q("How can the traffic be reduced?"),
       *table([["Method", "Keeps the exact pooled model?", "Comment"],
               ["Fewer or shallower trees, fewer bins", "yes", "a smaller model; may detect less"],
               ["Send only the smaller child's totals", "yes", "the sibling is the parent minus that child "
                "(standard in XGBoost and LightGBM)"],
               ["Skip empty bins", "yes", "deep nodes hold few rows; harder under masking"],
               ["Fewer features", "yes", "loses what the dropped features add"],
               ["Add trees instead of retraining", "yes, for the trees added", "update with new data at a "
                "fraction of the cost"],
               ["Send each controller's best splits only", "no", "much cheaper, no longer the pooled model"],
               ["Shorter numbers, quantised gradients", "no", "smaller messages, slightly different model"]],
              [56, 34, 76], "Table 2. Ways to cut training traffic."),
       Q("What happens with more controllers?"),
       P("The model stays exactly the pooled model at any number of controllers, so adding controllers adds "
         "the attacks they have seen without the drift that averaging suffers. Training traffic grows roughly "
         "in step with the number of controllers, and secure aggregation needs one key per pair of "
         "controllers. This has not been tested with the current detector beyond three controllers."),
       Q("How soon is a new attack learned elsewhere?"),
       P("Retraining and loading a model are quick. The limit is the data: the first controller that sees a "
         "new attack must record and label enough of it before the others can learn it. Federation spares the "
         "other controllers from having to see the attack themselves; it does not make protection instant.")]

# ---------------------------------------------------------------- 6
st += [P("6. The response", "h"),
       Q("Why delete flagged rules and also block hosts?"),
       P("Deleting flagged rules frees the table at once, but the attacker simply installs new rules. Blocking "
         "the host at its entry port stops the source. The block rule asks for evidence across many rules in a "
         "short time, far beyond the typical host, so one wrong score does not block anyone."),
       Q("Why permanent blocks, and what is the risk?"),
       P("A timed block lets the attacker return as soon as it ends. The risk is a normal host that suddenly "
         "opens many short connections (a flash crowd behind one address), which can look like an attacker. "
         "A variant that blocks only hosts whose rules are kept alive by refresh packets avoids this, at some "
         "cost against an attacker that stays under the volume limit.")]

# ---------------------------------------------------------------- 7
st += [P("7. How it is evaluated", "h"),
       Q("Is the traffic real?"),
       P("The normal traffic is real: public packet captures (the IMC-10 univ2 data-centre trace and "
         "bigFlows) replayed at fixed rates. The network is emulated: Mininet with Open vSwitch switches and a "
         "Ryu controller speaking real OpenFlow, on one machine. The attacks are generated by our own code, as "
         "in every LOFT paper, since no public capture of a real LOFT attack exists. Nothing has run on a live "
         "network or on hardware switches."),
       Q("How do we keep the evaluation honest?"),
       L("Every study is preregistered: hypotheses, settings and pass rules are written and approved before "
         "any code or run, and outcomes are reported as they fall."),
       L("Training and test traffic come from different recordings, and the test part of the capture is never "
         "used for training or for the threshold."),
       L("Baselines are rebuilt from their papers, and a version as close to each paper as possible was also "
         "tested."),
       L("Every run is kept, invalid runs are rerun once under a fixed rule, and all code and results are "
         "committed.")]

# ---------------------------------------------------------------- 8
st += [P("8. Limits stated plainly", "h"),
       L("Emulated network on one machine, three controllers, a small tree topology per controller."),
       L("Attacks are our own implementations of published attack patterns."),
       L("The training method is not new; the novelty is its use and evaluation for LOFT in SDN."),
       L("A cheating controller can hide an attack that only it has seen."),
       L("A sudden crowd behind one address can be blocked by the permanent block rule."),
       L("One feature set and one setting per model; nothing was tuned on the test data, and a tuned model "
         "might do better.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=18 * mm,
                        bottomMargin=18 * mm, title="FEVER: Answers to Design Questions", author="")
doc.build(st)
print(OUT)
