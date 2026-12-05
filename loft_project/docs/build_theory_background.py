"""Builds docs/fever_theory_background.pdf: the theoretical background of FEVER's detector and response,
arranged by the supervisor's questions (standard FL, features, convergence and number of controllers,
threat model and poisoning). Numbers from paper/main.tex, paper/tables/table_fedcost.tex,
results/tbfl/exposure.csv and results/features/report.md.

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_theory_background.py
"""
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fever_theory_background.pdf"
FD = "/usr/share/fonts/truetype/liberation/"
for n, f in (("LS", "LiberationSerif-Regular.ttf"), ("LS-B", "LiberationSerif-Bold.ttf"),
             ("LS-I", "LiberationSerif-Italic.ttf"), ("LS-BI", "LiberationSerif-BoldItalic.ttf")):
    pdfmetrics.registerFont(TTFont(n, FD + f))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I", boldItalic="LS-BI")

S = {
    "title": ParagraphStyle("title", fontName="LS-B", fontSize=14, leading=18, alignment=1, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="LS-I", fontSize=10.5, leading=13, alignment=1, spaceAfter=12),
    "h": ParagraphStyle("h", fontName="LS-B", fontSize=11.5, leading=14, spaceBefore=10, spaceAfter=4),
    "p": ParagraphStyle("p", fontName="LS", fontSize=11, leading=15, spaceAfter=5, alignment=4),
    "eq": ParagraphStyle("eq", fontName="LS", fontSize=11, leading=16, alignment=1, spaceBefore=2,
                         spaceAfter=6),
    "li": ParagraphStyle("li", fontName="LS", fontSize=11, leading=15, spaceAfter=3, leftIndent=14,
                         bulletIndent=4, alignment=4),
    "cell": ParagraphStyle("cell", fontName="LS", fontSize=9.5, leading=11.5),
    "cap": ParagraphStyle("cap", fontName="LS", fontSize=10, leading=12.5, alignment=1, spaceBefore=4,
                          spaceAfter=8),
}


def P(t, s="p"):
    # Keep a number on the same line as its unit.
    return Paragraph(re.sub(r"(\d) (%|s\b|ms\b|GB\b|MB\b|kbit/s)", r"\1&nbsp;\2", t), S[s])


def L(t):
    return Paragraph(re.sub(r"(\d) (%|s\b|ms\b|GB\b|MB\b)", r"\1&nbsp;\2", t), S["li"], bulletText="•")


def table(rows, widths, cap):
    t = Table([[Paragraph(c, S["cell"]) for c in r] for r in rows], colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return [P(cap, "cap"), t, Spacer(1, 6)]


st = [P("Theoretical Background of FEVER", "title"),
      P("The model behind the detector and the response, and answers to the supervisor's questions", "sub")]

st += [P("1. The problem", "h"),
       P("An OpenFlow switch holds at most <i>C</i> flow entries. An entry with idle timeout <i>T</i> is "
         "removed when no packet matches it for <i>T</i> seconds. The LOFT attacker of Cao et al. opens flows "
         "whose headers differ in a matched field and sends one packet per flow every <i>T</i> seconds. To "
         "hold <i>M</i> entries it needs only"),
       P("rate = <i>M</i> / <i>T</i> packets per second,", "eq"),
       P("so 1,700 entries with <i>T</i> = 10 s cost 170 packets per second, about 87 kbit/s. When the table "
         "is full, new benign flows cannot be installed and their packets go to the controller or are dropped. "
         "The defense therefore has two tasks: tell attack entries from benign ones (detection), and keep the "
         "attacker from installing them again (response)."),
       P("FEVER treats detection as binary classification of flow entries. For an entry <i>e</i> the "
         "controller computes a feature vector <i>x</i>(<i>e</i>) from what OpenFlow gives it: the packet "
         "count, byte count and duration of the entry, polled every second, and its own record of which host "
         "caused each installation. A model returns a score <i>s</i>(<i>e</i>) in [0, 1], and the entry is "
         "flagged if <i>s</i>(<i>e</i>) is at least a threshold <i>τ</i>.")]

st += [P("2. Why these features", "h"),
       P("The 17 features fall into three groups:"),
       L("<b>Entry (11):</b> packets, bytes, duration, mean packet size, packet rate, mean time between "
         "packets, packets since the last poll, idle polls, share of active polls, and the mean and "
         "coefficient of variation of the gaps between packets."),
       L("<b>Source host (3):</b> how many entries the host holds, how many it installed in the last "
         "interval, and the share of them with few packets."),
       L("<b>Table (3):</b> occupancy, installation rate and the mean packet interval over all entries."),
       P("Counts, durations and rates enter as log(1 + <i>x</i>), so a slow attack flow and a large benign "
         "flow lie on a similar scale. The reasoning is that a LOFT entry is made to look like a small "
         "benign flow, so the entry alone may not reveal it, while the host behind it holds many such "
         "entries. The source and table features carry that context."),
       P("Part A of the feature study (offline, completed 4 December) tested this reasoning. Training the "
         "same detector on subsets of the features gave:"),
       *table([["Features", "F1 (%)", "Recall, attacks seen by another controller (%)",
                "Recall, attacks seen by no one (%)", "Mimic recall (%)", "False alarms (%)"],
               ["All 17 (FEVER)", "86.8", "90.5", "19.6", "60.9", "0.72"],
               ["Entry only (11)", "83.4", "88.4", "7.5", "62.3", "0.08"],
               ["No source (14)", "83.9", "86.8", "8.8", "46.7", "0.25"],
               ["DDoS flow features (6)", "83.2", "87.6", "10.2", "61.1", "0.14"],
               ["Source only (3)", "64.9", "43.4", "35.4", "37.2", "0.12"]],
              [38, 15, 37, 33, 20, 22],
              "Table 1. Feature subsets, offline, T1B test recordings (results/features/report.md)."),
       P("The per-entry features already detect most attacks, including Mimic. Removing the source features "
         "lowers F1 by 2.9 points, short of the 3 points the preregistration asked for, so the paper's "
         "claim that the source features \"carry the signal\" is too strong and will be weakened. The source "
         "and table features help most on attacks no controller has seen (19.6 % against 7.5 % recall), "
         "at the price of more false alarms. The six DDoS flow features, which are what an OpenFlow "
         "controller can compute of the CICFlowMeter features used by Ali et al., reached 83.2 F1. Part B "
         "measures whether these differences matter for mitigation on the testbed; it is running now."),
       P("This also answers the remark that \"we are simply using a different input set\". The input is "
         "constrained by OpenFlow: a controller sees counters, not packets, so the packet-level features "
         "of the DDoS papers (flags, header lengths, per-packet gaps, backward direction) cannot be "
         "computed. The study shows how much is lost by using the features those papers can share with "
         "OpenFlow, and what the source and table context adds.")]

st += [P("3. The model: histogram-based gradient-boosted trees", "h"),
       P("XGBoost builds <i>K</i> regression trees one after another. Each tree is fitted to the gradients "
         "of the loss at the current prediction. With the logistic loss, a row <i>i</i> with label "
         "<i>y<sub>i</sub></i> and prediction <i>p<sub>i</sub></i> has"),
       P("<i>g<sub>i</sub></i> = <i>p<sub>i</sub></i> − <i>y<sub>i</sub></i>, &nbsp;&nbsp;&nbsp; "
         "<i>h<sub>i</sub></i> = <i>p<sub>i</sub></i> (1 − <i>p<sub>i</sub></i>).", "eq"),
       P("The histogram method divides each feature <i>j</i> into at most 256 bins. For a tree node it sums "
         "the derivatives of the node's rows per bin <i>b</i>:"),
       P("<i>G<sub>jb</sub></i> = Σ<sub><i>i</i> ∈ <i>b</i></sub> <i>g<sub>i</sub></i>, "
         "&nbsp;&nbsp;&nbsp; <i>H<sub>jb</sub></i> = Σ<sub><i>i</i> ∈ <i>b</i></sub> "
         "<i>h<sub>i</sub></i>. &nbsp;&nbsp;&nbsp; (1)", "eq"),
       P("A split at a bin boundary sends rows with sums <i>G<sub>L</sub></i>, <i>H<sub>L</sub></i> to one "
         "child and <i>G<sub>R</sub></i>, <i>H<sub>R</sub></i> to the other. Its gain is"),
       P("gain = ½ [ <i>G<sub>L</sub></i><super>2</super> / (<i>H<sub>L</sub></i> + λ) + "
         "<i>G<sub>R</sub></i><super>2</super> / (<i>H<sub>R</sub></i> + λ) − "
         "(<i>G<sub>L</sub></i> + <i>G<sub>R</sub></i>)<super>2</super> / (<i>H<sub>L</sub></i> + "
         "<i>H<sub>R</sub></i> + λ) ] − γ, &nbsp;&nbsp;&nbsp; (2)", "eq"),
       P("and a leaf with sums <i>G</i>, <i>H</i> gets the weight <i>w</i> = −η <i>G</i> / "
         "(<i>H</i> + λ). The split with the largest gain over all features and bins is chosen. The key "
         "property is that <b>the gain and the leaf weights depend on the rows only through the sums in "
         "(1)</b>. FEVER uses <i>K</i> = 300 trees of depth 6, η = 0.1, λ = 1, γ = 0 and 256 "
         "bins.")]

st += [P("4. Why the federated training is exact", "h"),
       P("Suppose controller <i>c</i> holds rows <i>R<sub>c</sub></i>, and the controllers agree on the "
         "same bin edges. Sums are additive over disjoint sets of rows, so for every node, feature and bin"),
       P("<i>G<sub>jb</sub></i> = Σ<sub><i>c</i></sub> <i>G<sub>jb</sub><super>c</super></i>, "
         "&nbsp;&nbsp;&nbsp; <i>H<sub>jb</sub></i> = Σ<sub><i>c</i></sub> "
         "<i>H<sub>jb</sub><super>c</super></i>,", "eq"),
       P("where <i>G<sub>jb</sub><super>c</super></i> is computed by controller <i>c</i> on its "
         "own rows. Each controller sends its local sums, the aggregator adds them, and every controller "
         "receives the same totals. It then evaluates (2) on the same numbers, picks the same split, and "
         "applies it to its own rows. Leaf weights come from the same totals. By induction over nodes and "
         "trees, every controller ends with the same 300 trees that XGBoost would build on the pooled rows. "
         "No row, feature value or label leaves a controller; only per-bin sums do."),
       P("The one source of difference is the bin edges. Pooled XGBoost computes quantiles over all rows; "
         "the federated version merges the controllers' quantile sketches. On our data the two models differ "
         "by 0.3 points of F1 (86.8 federated, 86.5 pooled). This is why we call the training lossless: it "
         "loses nothing relative to pooling the data, apart from the bin edges."),
       P("This scheme is not new. Horizontal histogram-based federated XGBoost is part of XGBoost's own "
         "federated mode and NVIDIA FLARE, and FederBoost (arXiv 2011.02796) describes the same idea. The "
         "paper should cite them. FEVER's contribution is not the algorithm but its use for LOFT on SDN "
         "controllers, the evaluation by exposure (which controller has seen which attack), and the link "
         "between the detector and the blocking rules.")]

st += [P("5. Why standard federated learning was not adopted directly", "h"),
       P("FedAvg and FedProx train a model locally at each client and average the parameters. They need a "
         "model whose parameters can be averaged, that is a neural network or a linear model. A tree's "
         "parameters are split features, thresholds and leaves; two trees cannot be averaged into a "
         "meaningful tree. The usual tree alternative, federated bagging, collects trees trained locally, "
         "so each tree still sees only one controller's attacks."),
       P("The data here is strongly non-IID by design: each controller has benign traffic and its own two "
         "attacks. Averaging local models then gives a model that is good on each controller's own attacks "
         "and weak on the others, which is the case that matters. The histogram scheme avoids this because "
         "each split is chosen on the sums over all controllers, exactly as if the data were in one place."),
       *table([["Training", "Shared", "F1 (%)", "Recall, other controller (%)", "Mimic recall (%)",
                "Data (MB)", "Time (s)"],
               ["Local only (C3)", "nothing", "78.4", "75.8", "0.2", "0", "–"],
               ["FedAvg", "weights", "74.7", "70.7", "0.1", "0.4", "32"],
               ["FedProx", "weights", "75.9", "71.4", "1.1", "0.4", "27"],
               ["Federated XGBoost bagging", "trees", "78.5", "75.8", "0.1", "173", "212"],
               ["Lossless federated XGBoost (FEVER)", "histograms", "86.8", "90.5", "60.9", "2,601", "38"],
               ["Pooled XGBoost (upper bound)", "rows and labels", "86.5", "90.5", "61.1", "27.6", "–"]],
              [46, 25, 14, 29, 20, 19, 14],
              "Table 2. Federated training schemes on the same data, T1B test recordings (paper, federation cost table)."),
       P("FedAvg, FedProx and bagging gained nothing over local training on the attacks the local "
         "controller had not seen; the lossless scheme matched pooled training. The cost is communication: "
         "2.6 GB of histograms against 0.4 MB of weights.")]

st += [P("6. Convergence, number of controllers and timing", "h"),
       P("<b>Convergence.</b> FedAvg converges over many rounds, and its result depends on the number of "
         "clients, their data skew and the rounds. The histogram scheme has no such convergence process. "
         "Each tree is built exactly, in one exchange per tree level, and after 300 trees the model is the "
         "one pooled training would give. Adding controllers does not slow convergence or change the model "
         "for the same pooled data; it only adds data, which is what improves detection of attacks seen "
         "elsewhere."),
       P("<b>Cost with more controllers.</b> Each controller sends, per node, 17 features × 256 bins "
         "× 2 sums, whatever its number of rows. The total data grows linearly with the number of "
         "controllers, and the aggregator's additions grow the same way. With secure aggregation each "
         "controller computes one mask per other controller, so the masking work over all controllers grows "
         "with the square of their number; for three controllers it took 6.3 GB and 796 s. We have tested only three controllers; scaling to more is a proposed study."),
       P("<b>Timing of a timing-based attack.</b> Training is offline and is not in the detection path. "
         "Online, each controller scores entries locally with the trained model: it polls every 1 s, scores "
         "the entries whose counters changed, and takes 20.8 ms per decision against 19.4 ms with no defense. "
         "The delay to a block is set by the poll interval, the 10 s window of the eviction rule and the 70 % "
         "occupancy at which FEVER starts, not by federated training. What training time affects is how soon "
         "a new attack, seen at one controller, protects the others after retraining. That \"time to "
         "protection\" has not been measured and is a proposed study.")]

st += [P("7. Threat model and poisoning", "h"),
       P("FEVER assumes switches and controllers are trusted, and that the controllers and aggregator follow "
         "the protocol but may inspect what they receive (honest but curious). The histograms describe a "
         "controller's traffic, so we added the pairwise masks of Bonawitz et al.: masked and unmasked "
         "training gave the same model bit for bit, and the aggregator learns only the totals."),
       P("Poisoning is outside this model and is not tested. In theory, a malicious controller can send any "
         "sums it likes, and since the aggregator adds them, one controller can move any split or leaf. Some "
         "attacks can be bounded from the formulas themselves: with the logistic loss, "
         "−1 &lt; <i>g<sub>i</sub></i> &lt; 1 and 0 &lt; <i>h<sub>i</sub></i> ≤ 0.25, so a controller "
         "with <i>n<sub>c</sub></i> rows must send |<i>G<super>c</super></i>| &lt; <i>n<sub>c</sub></i> and "
         "0 ≤ <i>H<super>c</super></i> ≤ <i>n<sub>c</sub></i> / 4 for every node. A check of these "
         "bounds stops arbitrary values but not label flipping, whose sums stay within bounds. A second line "
         "of defense is local validation: each controller rejects the model if it does worse on its own "
         "validation rows than its local model. These two checks, and a test with a flipping controller, "
         "form the proposed poisoning study. Note that secure aggregation hides each controller's sums, so the "
         "bound check would have to run inside the masked sum or be dropped.")]

st += [P("8. The response", "h"),
       P("Detection alone does not protect the table: an evicted entry is installed again within one "
         "timeout. Without ingress blocking, the attackers kept 23 % to 35 % of the table. FEVER therefore "
         "blocks hosts. After each poll, once the table is 70 % full, it evicts flagged entries and applies "
         "two rules over a 10 s window:"),
       L("<b>Eviction rule:</b> block host <i>h</i> if its evictions <i>E<sub>h</sub></i> are at least 50, "
         "at least 3 times the median host's (floored at 10), and at least 20 % of the entries it held. The "
         "last condition keeps a busy benign host with occasional false alarms from being blocked."),
       L("<b>Volume rule:</b> when the table is 90 % full, block a host that holds more than <i>X</i> "
         "entries and at least 3 times the median host. <i>X</i> is 1.5 times the most entries a benign host "
         "held in calibration runs. This rule needs no detector."),
       P("A blocked host loses its entries and gets a drop rule at its ingress port. The detector decides "
         "which entries are evicted and so drives the eviction rule; the volume rule is the backstop for "
         "attacks the detector misses. Blocks are permanent, because a released LOFT attacker returns at "
         "once.")]

st += [P("9. Summary for the supervisor", "h"),
       L("The federated algorithm is known; the claim is that it is the right one here, because it is "
         "exact under strongly non-IID data, while FedAvg, FedProx and tree bagging gained nothing."),
       L("The features are limited by OpenFlow to counters. The per-entry features do most of the work; "
         "the source and table features add detection of unseen attacks at higher false alarms."),
       L("There is no convergence problem in the FedAvg sense; more controllers cost linear communication "
         "and add data. Training is offline, so detection timing does not depend on it."),
       L("The threat model is honest but curious, with secure aggregation. Poisoning is open; bound checks "
         "and local validation are the proposed defense and study.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=20 * mm,
                        bottomMargin=20 * mm, title="Theoretical Background of FEVER", author="")
doc.build(st)
print(OUT)
