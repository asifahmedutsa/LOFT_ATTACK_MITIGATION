"""Builds docs/fever_supervisor_answers_plain.pdf: the answers of docs/fever_supervisor_answers.pdf written
for a reader with no background in networking or machine learning. Same numbers, same sources
(paper/main.tex, results/testbed_prereg_final, results/features, results/testbed_features,
results/poisoning, results/testbed_poison); only the wording, a basics section and one figure are new.

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_supervisor_answers_plain.py
"""
import re

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fever_supervisor_answers_plain.pdf"
FD = "/usr/share/fonts/truetype/liberation/"
for n, f in (("LS", "LiberationSerif-Regular.ttf"), ("LS-B", "LiberationSerif-Bold.ttf"),
             ("LS-I", "LiberationSerif-Italic.ttf"), ("LS-BI", "LiberationSerif-BoldItalic.ttf")):
    pdfmetrics.registerFont(TTFont(n, FD + f))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I", boldItalic="LS-BI")

S = {
    "title": ParagraphStyle("title", fontName="LS-B", fontSize=14, leading=18, alignment=1, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="LS-I", fontSize=10.5, leading=13, alignment=1, spaceAfter=10),
    "h": ParagraphStyle("h", fontName="LS-B", fontSize=12, leading=15, spaceBefore=10, spaceAfter=4,
                        keepWithNext=1),
    "q": ParagraphStyle("q", fontName="LS-B", fontSize=11.5, leading=14.5, spaceBefore=12, spaceAfter=3,
                        keepWithNext=1),
    "a": ParagraphStyle("a", fontName="LS", fontSize=11, leading=15, spaceAfter=5, alignment=4,
                        keepWithNext=1),
    "p": ParagraphStyle("p", fontName="LS", fontSize=11, leading=15, spaceAfter=4, alignment=4),
    "li": ParagraphStyle("li", fontName="LS", fontSize=11, leading=15, spaceAfter=2, leftIndent=14,
                         bulletIndent=4, alignment=4),
    "wh": ParagraphStyle("wh", fontName="LS-BI", fontSize=10.5, leading=13, spaceBefore=5, spaceAfter=4,
                         keepWithNext=1),
    "w": ParagraphStyle("w", fontName="LS", fontSize=11, leading=15, spaceBefore=3, spaceAfter=5,
                        alignment=4, leftIndent=8, borderPadding=(4, 4, 4, 4), borderColor=colors.grey,
                        borderWidth=0.4),
    "cell": ParagraphStyle("cell", fontName="LS", fontSize=9.5, leading=11.5),
    "cap": ParagraphStyle("cap", fontName="LS", fontSize=10, leading=12.5, alignment=1, spaceBefore=3,
                          spaceAfter=6),
}


def fix(t):
    return re.sub(r"(\d) (%|s\b|ms\b|GB\b|MB\b)", r"\1&nbsp;\2", t)


def P(t, s="p"):
    return Paragraph(fix(t), S[s])


def L(t):
    return Paragraph(fix(t), S["li"], bulletText="•")


def A(t):
    """The short answer to a question."""
    return P("<b>Short answer.</b> " + t, "a")


def W(*ts):
    """The reason behind an answer, in plain words."""
    return [P("Why it works this way", "wh")] + [Paragraph(fix(t), S["w"]) for t in ts]


def table(rows, widths, cap):
    t = Table([[Paragraph(fix(c), S["cell"]) for c in r] for r in rows], colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return [KeepTogether([P(cap, "cap"), t]), Spacer(1, 4)]


def setting():
    """Figure 1: three controllers, their switches and the aggregator."""
    W_, H_ = 160 * mm, 64 * mm
    d = Drawing(W_, H_)

    def box(x, y, w, h, text, size=9, bold=False):
        d.add(Rect(x, y, w, h, fillColor=colors.white, strokeColor=colors.black, strokeWidth=0.6))
        d.add(String(x + w / 2, y + h / 2 - size / 3, text, fontName="LS-B" if bold else "LS", fontSize=size,
                     textAnchor="middle"))

    ax, aw = W_ / 2 - 42 * mm, 84 * mm
    box(ax, H_ - 11 * mm, aw, 9 * mm, "Aggregator: adds up the summaries", 9.5, True)
    notes = ["has seen Mimic", "", "has never seen Mimic"]
    for i, c in enumerate(("C1", "C2", "C3")):
        cx = 8 * mm + i * 50 * mm
        box(cx, H_ - 34 * mm, 44 * mm, 9 * mm, f"Controller {c}", 9.5, True)
        d.add(Line(cx + 22 * mm, H_ - 25 * mm, cx + 22 * mm, H_ - 11 * mm, strokeWidth=0.6,
                   strokeDashArray=[2, 2]))
        d.add(String(cx + 23.5 * mm, H_ - 19 * mm, "summaries only", fontName="LS-I", fontSize=8))
        for j in range(3):
            sx = cx + j * 15 * mm
            d.add(Line(cx + 22 * mm, H_ - 34 * mm, sx + 7 * mm, H_ - 44 * mm, strokeWidth=0.4))
            box(sx, H_ - 51 * mm, 14 * mm, 7 * mm, "switch", 8)
        if notes[i]:
            d.add(String(cx + 22 * mm, H_ - 58 * mm, notes[i], fontName="LS-I", fontSize=9,
                         textAnchor="middle"))
    return [d, P("Figure 1. The setting. Each controller manages three switches. To train the shared detector, "
                 "the controllers send only summaries of their data, never the traffic records themselves.",
                 "cap")]


st = [P("FEVER: Answers to the Supervisor's Questions in Plain Words", "title"),
      P("Written for a reader with no background in networking or machine learning", "sub")]

# ---------------------------------------------------------------- basics
st += [P("The basics, in one page", "h"),
       P("<b>The switch and its table.</b> A network switch passes traffic between computers. For every "
         "conversation it carries (a <i>flow</i>), it keeps a rule in a small memory called the <i>flow "
         "table</i>. Our switches hold 3,500 rules. A rule stays as long as packets keep using it; if no packet "
         "arrives for 10 seconds (the <i>idle timeout</i>), the switch deletes it. When the table is full, a new "
         "conversation cannot get a rule, and its traffic is delayed or lost."),
       P("<b>The attack (LOFT, low-rate flow table overflow).</b> The attacker opens many fake conversations "
         "and sends one small packet to each just before its 10 seconds run out. Each fake conversation costs "
         "almost nothing, so about 170 small packets per second keep about 1,700 rules alive, half the table. "
         "It is like reserving half the tables in a restaurant and stopping by each one every few minutes so "
         "that the reservation is never cancelled. Because the traffic is so light, the usual flood detectors "
         "do not notice it."),
       P("<b>Controllers.</b> A controller is the computer that manages a group of switches. In our testbed "
         "there are three controllers, C1, C2 and C3, each with three switches (Figure 1). Think of them as "
         "three branches of one company."),
       P("<b>The detector.</b> A program that looks at the counters of each rule (packets, bytes, age) and "
         "decides \"attack\" or \"normal\". It learns from labelled examples. Ours is XGBoost, a standard method "
         "that builds many small decision trees, each a short list of yes/no questions such as \"is the time "
         "between packets longer than 8 seconds?\"."),
       P("<b>Federated learning (FL).</b> The three controllers train one shared detector without sending "
         "their traffic records to each other. They send only summaries."),
       P("<b>FEVER</b> has two parts: (1) a shared detector trained with federated learning, and (2) a "
         "response: when the table is 70 % full, FEVER deletes the rules of hosts that look like attackers and "
         "then blocks those hosts for good at the port where they connect.")]
st += setting()

# ---------------------------------------------------------------- Q1
st += [P("Q1. Federated learning is already standard for attack detection. Is FEVER just federated learning "
         "with a different set of inputs?", "q"),
       A("Partly yes, and we no longer claim otherwise. Neither the training method nor the inputs are new. "
         "What is new is what we measured."),
       P("Each controller sees different attacks. In our tests, C1 has seen a disguised attack called Mimic "
         "and C3 never has. The question we answer is: can C3 still recognise Mimic after training together "
         "with C1, and how much does that protect C3's switches? No LOFT paper and no federated attack-detection "
         "paper we read measures this."),
       *table([["C3's detector", "Mimic rules it catches", "Share of the table held by the attackers",
                "New conversations that get through"],
               ["Trained on C3's data alone", "0.2 %", "15.7 %", "63 %"],
               ["Trained together with C1 and C2 (FEVER)", "60.9 %", "4.9 %", "98 %"]],
              [56, 30, 44, 36], "Table 1. What training together gives C3 against an attack only C1 has seen."),
       P("<b>One sentence for the board:</b> we do not propose a new learning method; we show which existing "
         "kind of federated learning passes knowledge of an attack from the controller that saw it to the ones "
         "that did not, and how much better the switches are protected as a result.")]
st += W("A decision tree is built by trying possible questions (\"is the gap between packets longer than "
        "8 seconds?\") and choosing the one that best separates attack from normal examples. To judge a "
        "question, the method needs only <i>totals</i>: how many examples of each kind fall on each side "
        "(technically, weighted totals called gradient sums).",
        "Totals from different places can simply be added. If C1 has 10 Mimic examples on one side and C3 has "
        "none, the shared total is 10, exactly as if all the data were in one place. It is like counting votes "
        "in three districts and adding the counts: the national result is exact and no vote is lost. So C1's "
        "Mimic examples shape every question in the shared trees, and C3 learns to recognise Mimic without ever "
        "seeing a single Mimic record.")

# ---------------------------------------------------------------- Q2
st += [P("Q2. Why can existing federated-learning solutions not be used directly for LOFT?", "q"),
       A("For three reasons: they need information a switch does not give, the way they combine models "
         "loses rare knowledge, and they only detect, while LOFT also needs blocking."),
       L("<b>Missing inputs.</b> Federated attack detectors in the literature read the inside of each packet "
         "(flags, header lengths, time between packets). A controller sees only three numbers per rule: packets, "
         "bytes and age."),
       L("<b>Averaging loses rare knowledge.</b> The common method (FedAvg, and its variant FedProx) lets each "
         "controller train its own model and then averages the models. Another method lets the controllers' "
         "trees vote. Either way, an attack known to one controller out of three is outvoted by the two that "
         "never saw it."),
       L("<b>Detection is not enough.</b> If you delete an attacker's rule, its next small packet, within "
         "10 seconds, creates the rule again at no extra cost. Deleting without blocking still left the "
         "attackers 23 % to 35 % of the table."),
       *table([["How the detector was trained", "Attacks seen only by another controller: share caught",
                "Mimic: share caught"],
               ["Each controller alone", "75.8 %", "0.2 %"],
               ["FedAvg (average the models)", "70.7 %", "0.1 %"],
               ["FedProx (average, with a correction)", "71.4 %", "1.1 %"],
               ["Trees vote", "75.8 %", "0.1 %"],
               ["Add up the totals (FEVER)", "90.5 %", "60.9 %"],
               ["All data in one place (best possible)", "90.5 %", "61.1 %"]],
              [66, 60, 34], "Table 2. Common federated methods against FEVER's method, on the same data."),
       P("<b>The other LOFT defenses</b> (FTMaster, FTOP, FTODefender, FloRa, DMS-BTT, rDefender) learn from "
         "one network and are tested on one kind of attack at several strengths. Against the two disguised "
         "attacks, Mimic and Aware, which look like normal traffic, all six left the attackers 33 % to 49 % of "
         "the table, about the same as having no defense. FEVER left 4.9 % and 14.1 %.")]
st += W("<b>Averaging.</b> Picture three doctors, one of whom has seen a rare disease. If a patient with "
        "that disease asks all three and takes the average opinion, two say \"healthy\", and the answer is "
        "\"probably healthy\". Each controller's model treats Mimic as normal unless that controller has seen "
        "it, so the average does too. The more the controllers' experience differs, the worse averaging works, "
        "and in LOFT it differs completely. With voting, Mimic gets about one vote in three and loses.",
        "<b>Blocking.</b> Deleting an attack rule is like towing a car from a reserved space when its owner "
        "comes back within a minute: it changes nothing. The attacker pays for its packets, not for its rules, "
        "so only cutting off the attacking host ends the attack.",
        "<b>The other defenses.</b> A detector that learns from examples recognises things that look like its "
        "examples. These defenses learned from attacks with tiny packets, one packet per refresh and one source. "
        "Mimic and Aware use normal packet sizes, a few packets per refresh and up to 256 source addresses, so "
        "to those detectors they look normal. It is like a guard trained only on people wearing masks.")

# ---------------------------------------------------------------- Q3
st += [P("Q3. What are the selected features?", "q"),
       A("17 measurements (features), all computed from what a switch reports to its controller."),
       L("<b>About each rule (11):</b> packets, bytes, age, average packet size, packets per second, average "
         "time between packets, packets since the last check, number of checks with no new packet, share of "
         "checks with traffic, and the average and spread of the time between packets."),
       L("<b>About the host that caused the rule (3):</b> how many rules the host holds, how many it created "
         "in the last few seconds, and what share of them carry very few packets."),
       L("<b>About the whole table (3):</b> how full it is, how fast new rules arrive, and the average time "
         "between packets over all rules.")]
st += W("The controller checks every switch once a second and gets, for each rule, only its packet count, "
        "byte count and age, plus which host caused it. Every feature is calculated from these. The attack shows "
        "up at three levels: each fake rule is nearly idle, one host holds many of them, and the table fills. "
        "The three groups of features look at exactly these three levels.")

# ---------------------------------------------------------------- Q4
st += [P("Q4. How much does the choice of features matter for detecting LOFT?", "q"),
       A("Little for protecting the switch, more for catching attacks nobody has seen before and for "
         "avoiding false alarms. We tested this by training the same detector on three different feature sets "
         "(a study whose plan was fixed in advance)."),
       *table([["Features used", "Attacks no controller has seen: share caught", "Mimic: share caught",
                "Normal rules wrongly flagged", "Testbed, Mimic: table share held by attackers"],
               ["All 17 (FEVER)", "19.6 %", "60.9 %", "0.72 %", "5.35 %"],
               ["Without the 3 host features", "8.8 %", "46.7 %", "0.25 %", "7.64 %"],
               ["6 standard DDoS features about each rule", "10.2 %", "61.1 %", "0.14 %", "5.63 %"]],
              [46, 32, 24, 26, 32], "Table 3. The same detector with different features."),
       L("Simple per-rule features already catch most attacks, Mimic included."),
       L("The host and table features double the share caught of attacks nobody has seen (19.6 % against "
         "8.8 % and 10.2 %), at the price of more false alarms."),
       L("On the testbed, all three versions blocked every attacker. Without the host features, FEVER deleted "
         "3 to 4 normal rules per minute instead of fewer than one."),
       P("The paper will therefore say that the feature set matters little for protection, and will drop the "
         "claim that the host features are what makes FEVER work.")]
st += W("<b>The attack cannot hide its main sign.</b> To keep a fake rule alive cheaply, the attacker must "
        "send about one packet just before each 10-second timeout. So the time between packets of an attack "
        "rule is always close to 10 seconds. Sending more often would hide this, but would multiply the "
        "attacker's cost. That is why this one measurement accounts for 57 % of the detector's decisions, and "
        "why simple features are enough for most attacks.",
        "<b>Host features help with new disguises.</b> \"One host holds many almost empty rules\" stays true "
        "whatever disguise the attacker uses, so these features still work on attacks never seen in training.",
        "<b>Blocking makes up for detector mistakes.</b> FEVER blocks a host after about 50 of its rules are "
        "deleted within 10 seconds. An attacker holding 1,700 rules refreshes about 170 of them every second, so "
        "even a detector that catches only half of them reaches 50 in under a second once FEVER starts at 70 % "
        "occupancy. When the attacker is blocked therefore depends on when the table reaches 70 %, not on how "
        "good the detector is, and better and worse detectors protect the switch almost equally well.")

# ---------------------------------------------------------------- Q5
st += [P("Q5. LOFT is about timing. With more controllers, does the time federated learning needs to "
         "converge affect detection or packet loss?", "q"),
       A("Not during an attack. Detection uses a model each controller already has; training happens "
         "beforehand. Training time matters only for how quickly a brand-new attack is learned."),
       L("<b>Detection is local and fast.</b> Each controller checks its switches every second and needs "
         "20.8 ms per decision. Nothing is sent to other controllers at that moment."),
       L("<b>Training has no convergence problem.</b> FedAvg repeats rounds of averaging and only gets close to "
         "the best model. FEVER adds exact totals, so it builds exactly the same trees as training on all data "
         "in one place, in a fixed number of steps, whether there are 3 controllers or 10."),
       L("<b>More controllers cost more messages, not accuracy.</b> For 3 controllers, training sent 2.6 GB "
         "and took 38 s. The amount grows in proportion to the number of controllers."),
       L("<b>What we have not measured yet:</b> when a new attack appears at one controller, the others are "
         "unprotected until the detector is retrained and installed. This waiting time, and the traffic lost "
         "during it, is the first experiment we propose.")]
st += W("There are two clocks. The fast one is the attack: the table takes roughly 85 to 90 seconds to "
        "reach 70 %, and FEVER reacts within about 10 seconds after that. The slow one is training, done in "
        "advance, and the detector does not change during an attack. It is like a guard who works from the "
        "rulebook they were given this morning; the rulebook is updated at night, so how long the update takes "
        "does not slow the guard down.",
        "Adding totals is exact arithmetic, not a guessing process that needs many rounds, so the number of "
        "controllers does not change the result. It changes only the work: the number of messages grows in "
        "proportion to the number of controllers, and faster (with its square) when the privacy protection of "
        "Q6 is used.")

# ---------------------------------------------------------------- Q6
st += [P("Q6. What is the threat model, that is, what can the attacker do and what do we trust?", "q"),
       L("<b>The attacker</b> controls one or more computers inside the network. It knows the 10-second "
         "timeout and the table size, and chooses how often to send, the packet sizes, and which source "
         "addresses to use (its own, one of 256, or forged ones)."),
       L("<b>We trust</b> the switches and controllers to run correctly. The controllers and the aggregator "
         "follow the training steps but may look at what they receive (\"honest but curious\")."),
       L("<b>Privacy.</b> Each controller's totals are hidden from the aggregator by secure aggregation. The "
         "detector came out exactly the same, and training took 2.1 % longer.")]
st += W("A controller's totals say something about its network's traffic, so we hide them. Every pair of "
        "controllers agrees on a secret random number; one adds it to what it sends, the other subtracts it. "
        "Each message alone looks random, but when the aggregator adds all messages, the secret numbers cancel "
        "and only the true total remains, which is all training needs. It is like a salary survey in which "
        "each person adds a secret amount agreed with a colleague who subtracts the same amount: the total "
        "is correct, but nobody's own salary is revealed.")

# ---------------------------------------------------------------- Q7
st += [P("Q7. What if one controller is dishonest and corrupts (poisons) the shared training?", "q"),
       A("We tested this with C1 as the dishonest controller (plan fixed in advance). Crude cheating is "
         "caught. Hiding an attack that only the cheater has seen is not."),
       *table([["What C1 does", "Effect on the shared detector", "Caught?"],
               ["Sends false totals", "The detector stops working", "Yes: the totals break a limit that "
                "honest totals always respect, in the first tree"],
               ["Swaps all its \"attack\" and \"normal\" labels", "Overall score falls from 86.8 to 73.6 out "
                "of 100", "Yes: C2 tests the new detector on its own data and rejects it"],
               ["Relabels only its Mimic examples as normal", "Mimic caught falls from 60.4 % to 0.1 %",
                "No"]],
              [54, 50, 60], "Table 4. One of three controllers cheating."),
       P("On the testbed, with Mimic hidden, the attackers held 15.0 % of the table instead of 4.6 %, were "
         "blocked after 141 s instead of 78 s, and only 60 % of new conversations got through instead of 99 %. "
         "This weakness applies to any federated detector, and the paper will say so.")]
st += W("<b>False totals.</b> Each example can add only a limited amount to a total, so an honest total "
        "can never exceed a known bound, much as a class of 30 pupils cannot have 300 pupils present. "
        "Totals multiplied by ten break that bound at once.",
        "<b>Swapped labels.</b> Wrong labels on real data still give totals within the bound, so the check "
        "cannot see them. But the damage shows everywhere, so C2 notices when it tests the new detector.",
        "<b>The hidden attack.</b> C2 and C3 can test the detector only on their own data, and they have no "
        "Mimic. On everything they can check, the honest and the corrupted detector behave the same. The very "
        "thing that makes federation useful, learning what only another controller knows, is what nobody else "
        "can verify: whoever alone knows something can also lie about it.")

# ---------------------------------------------------------------- Q8
st += [P("Q8. What can the work claim as contributions, and what are feasible next steps?", "q"),
       P("<b>Contributions the paper can defend:</b>", "a"),
       L("A way of evaluating defenses by who has seen each attack (this controller, another controller, "
         "nobody), which shows what federation adds and what it cannot."),
       L("Evidence that averaging-based federated learning passes on almost no knowledge between controllers "
         "that see different attacks, while adding exact totals does."),
       L("A side-by-side test of six published LOFT defenses against seven kinds of attack on one testbed. It "
         "shows that the kind of attack decides which defense wins: FTODefender is best on plain attacks and "
         "fails on disguised ones."),
       L("Measured limits: the choice of features matters little once blocking is in place, and a dishonest "
         "controller can hide an attack only it has seen."),
       P("<b>Feasible next steps:</b>", "a"),
       L("<b>Time to protection</b> (answers Q5): how long the other controllers stay unprotected after a new "
         "attack appears, for 3, 6 and 9 controllers. About one day of work."),
       L("<b>Fairness of the comparison</b> (running now): versions of the six other defenses that follow "
         "their papers more closely, and a check that we reproduce one paper's (DMS-BTT's) published result."),
       L("<b>Defense against hidden attacks</b> (follows Q7): accept an attack label only if more than one "
         "controller supports it, and measure what that costs."),
       L("<b>Attacks still unsolved:</b> Slow (forged addresses, few rules) is stopped by no method, and an "
         "attacker that stays just under FEVER's limit (EVX) still holds 17.7 % of the table.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=18 * mm,
                        bottomMargin=18 * mm, title="FEVER: Answers to the Supervisor's Questions in Plain Words",
                        author="")
doc.build(st)
print(OUT)
