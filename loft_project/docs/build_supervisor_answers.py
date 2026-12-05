"""Builds docs/fever_supervisor_answers.pdf: short answers to the supervisor's questions, one per
section, with the numbers behind each. Numbers from paper/main.tex, paper/tables/table_fedcost.tex,
results/testbed_prereg_final, results/features, results/testbed_features, results/poisoning and
results/testbed_poison.

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_supervisor_answers.py
"""
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fever_supervisor_answers.pdf"
FD = "/usr/share/fonts/truetype/liberation/"
for n, f in (("LS", "LiberationSerif-Regular.ttf"), ("LS-B", "LiberationSerif-Bold.ttf"),
             ("LS-I", "LiberationSerif-Italic.ttf"), ("LS-BI", "LiberationSerif-BoldItalic.ttf")):
    pdfmetrics.registerFont(TTFont(n, FD + f))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I", boldItalic="LS-BI")

S = {
    "title": ParagraphStyle("title", fontName="LS-B", fontSize=14, leading=18, alignment=1, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="LS-I", fontSize=10.5, leading=13, alignment=1, spaceAfter=10),
    "q": ParagraphStyle("q", fontName="LS-B", fontSize=11.5, leading=14.5, spaceBefore=10, spaceAfter=3,
                        keepWithNext=1),
    "a": ParagraphStyle("a", fontName="LS-BI", fontSize=11, leading=15, spaceAfter=4, alignment=4,
                        keepWithNext=1),
    "p": ParagraphStyle("p", fontName="LS", fontSize=11, leading=15, spaceAfter=4, alignment=4),
    "li": ParagraphStyle("li", fontName="LS", fontSize=11, leading=15, spaceAfter=2, leftIndent=14,
                         bulletIndent=4, alignment=4),
    "wh": ParagraphStyle("wh", fontName="LS-BI", fontSize=10.5, leading=13, spaceBefore=4, spaceAfter=4,
                         keepWithNext=1),
    "w": ParagraphStyle("w", fontName="LS", fontSize=11, leading=15, spaceBefore=3, spaceAfter=4,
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


def W(t):
    """The theoretical reason behind an answer."""
    return Paragraph(fix(t), S["w"])


def table(rows, widths, cap):
    t = Table([[Paragraph(fix(c), S["cell"]) for c in r] for r in rows], colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return [P(cap, "cap"), t, Spacer(1, 4)]


st = [P("FEVER: Answers to the Supervisor's Questions", "title"),
      P("One answer per question, the measurement behind it, and the theoretical reason", "sub")]

st += [P("Q1. FL is standard for attack detection; is FEVER only FL with a different input set?", "q"),
       P("Partly yes, and we no longer claim otherwise. The new part is what we measured, not the algorithm "
         "or the features.", "a"),
       L("The algorithm is known: histogram-based federated XGBoost exists in XGBoost's federated mode, NVIDIA "
         "FLARE and FederBoost. The paper will cite them."),
       L("The features are not what makes FEVER work (Q4): six per-flow DDoS features did almost as well."),
       L("What is new: in LOFT, each controller sees different attacks. We measured whether federated "
         "training lets a controller detect an attack only another controller has seen, and how much of that "
         "survives on a real network. None of the LOFT or FL-DDoS papers we read measures this."),
       *table([["Controller C3 (never saw Mimic)", "Mimic detected", "Attackers' share of the table (testbed)",
                "New connections that succeed"],
               ["Trained alone", "0.2 %", "15.7 %", "63 %"],
               ["Federated with C1 and C2 (FEVER)", "60.9 %", "4.9 %", "98 %"]],
              [52, 28, 50, 36], "Table 1. What federation adds for an attack seen by another controller."),
       P("<b>Answer for the board:</b> we do not propose a new FL algorithm. We show which kind of FL "
         "transfers knowledge of a LOFT variant from the controller that saw it to the ones that did not, "
         "and how much that changes the protection of the switch.")]
st += [P("Why, in theory", "wh"), W("In gradient boosting, every split and every leaf depends on the data only through the sums "
         "G = sum of g<sub>i</sub> and H = sum of h<sub>i</sub> of the rows in each bin. Sums add across "
         "controllers, G = G<super>C1</super> + G<super>C2</super> + G<super>C3</super>, so each split "
         "minimises the loss over all controllers' rows together: the same tree as training on the pooled data. "
         "C1's Mimic rows enter the sums at every node, so the shared model learns Mimic for C3 although C3 never "
         "sends or receives a single Mimic row. Federation transfers knowledge only because nothing is averaged.")]

st += [P("Q2. Why can existing FL-based solutions not be adopted directly for LOFT?", "q"),
       P("Three concrete reasons, each measured.", "a"),
       L("<b>Their inputs do not exist in SDN.</b> FL-DDoS detectors use packet-level features (TCP flags, "
         "header lengths, per-packet gaps). An OpenFlow controller sees only each entry's packet count, byte "
         "count and duration."),
       L("<b>Their aggregation fails here.</b> FedAvg and FedProx average model weights. Because each "
         "controller saw different attacks, the average forgets the attacks seen elsewhere. Trees cannot be "
         "averaged at all."),
       L("<b>They stop at detection.</b> LOFT entries are reinstalled within one timeout, so detection without "
         "blocking leaves the attacker 23 % to 35 % of the table."),
       *table([["Training", "F1", "Recall, attacks seen by another controller", "Mimic recall"],
               ["Local only", "78.4 %", "75.8 %", "0.2 %"],
               ["FedAvg", "74.7 %", "70.7 %", "0.1 %"],
               ["FedProx", "75.9 %", "71.4 %", "1.1 %"],
               ["Federated tree bagging", "78.5 %", "75.8 %", "0.1 %"],
               ["Histogram FL (FEVER)", "86.8 %", "90.5 %", "60.9 %"],
               ["All data in one place (upper bound)", "86.5 %", "90.5 %", "61.1 %"]],
              [56, 22, 56, 30], "Table 2. Standard FL against histogram FL on the same data."),
       P("The other LOFT defenses (FTMaster, FTOP, FTODefender, FloRa, DMS-BTT, rDefender) all train on one "
         "network and are tested on one attack type at several strengths. On the disguised attacks Mimic and "
         "Aware, all six left the attackers 33 % to 49 % of the table, close to no defense; FEVER left "
         "4.9 % and 14.1 %.")]
st += [P("Why, in theory", "wh"), W("<b>FedAvg.</b> Each controller's model is optimal for its own data; C3's has no Mimic rows and "
         "treats that region as benign. The convergence bounds of FedAvg and FedProx carry an error term that "
         "grows with how different the controllers' gradients are, and disjoint attack sets make that "
         "difference as large as it can be. The average is biased towards benign for every attack only one "
         "controller has seen."),
       W("<b>Tree bagging.</b> The shared score is the mean of the controllers' scores. If one controller of "
         "three recognises an attack, the mean is about 1/3, below the decision threshold, so the attack is "
         "missed: Mimic recall 0.1 %."),
       W("<b>Detection alone.</b> To hold M entries the attacker sends M / T packets per second (1,700 entries, "
         "T = 10 s: 170 packets/s). An evicted entry costs it nothing: its next refresh, within T seconds, "
         "installs it again. Eviction does not change the attacker's steady state; only removing the source "
         "does. Hence FEVER blocks at the ingress port."),
       W("<b>The other LOFT defenses.</b> A classifier is guaranteed only on data like its training data. Their "
         "attack groups change only the burst size and gap of one attack (64-byte packets, one packet per "
         "refresh, one source), so their tests are interpolation. Mimic and Aware move the features those "
         "classifiers rely on (benign packet sizes, 1 to 3 packets, 256 sources) outside the training data, "
         "and the classifiers call them benign.")]

st += [P("Q3. What are the selected features?", "q"),
       P("17 features, all computed from what OpenFlow gives the controller.", "a"),
       L("<b>Entry (11):</b> packets, bytes, duration, mean packet size, packet rate, mean time between "
         "packets, packets since the last poll, idle polls, share of active polls, mean and variation of the "
         "gaps between packets."),
       L("<b>Source host (3):</b> entries the host holds, entries it installed in the last interval, share "
         "of them with few packets."),
       L("<b>Table (3):</b> occupancy, installation rate, mean packet interval over all entries.")]
st += [P("Why, in theory", "wh"), W("An OpenFlow controller sees, per entry, only its packet count, byte count and age, and it knows "
         "which host caused each installation. Every feature is a function of these. The entry features describe "
         "how a flow is refreshed, the source features what one host holds, and the table features the state of "
         "the whole switch; together they cover the three levels at which LOFT acts.")]

st += [P("Q4. What impact does the feature set have on LOFT detection?", "q"),
       P("Small on mitigation, larger on unseen attacks and false alarms. We trained the same detector on "
         "subsets of the features (preregistered study).", "a"),
       *table([["Features", "F1", "Attacks seen by no one", "Mimic", "False alarms", "Mimic, attackers' table "
                "share (testbed)"],
               ["All 17 (FEVER)", "86.8 %", "19.6 %", "60.9 %", "0.72 %", "5.35 %"],
               ["Without source-host features (14)", "83.9 %", "8.8 %", "46.7 %", "0.25 %", "7.64 %"],
               ["Six DDoS flow features", "83.2 %", "10.2 %", "61.1 %", "0.14 %", "5.63 %"]],
              [50, 18, 28, 18, 22, 34], "Table 3. Feature study (offline on T1B; testbed means over 3 seeds)."),
       L("The per-flow features already detect most attacks, Mimic included."),
       L("The source and table features double the detection of attacks no controller has seen (19.6 % "
         "against 7.5 % to 10.2 %), at more false alarms."),
       L("On the testbed, every detector blocked every attacker, because the blocking rules make up for "
         "detector errors. Without the source features, FEVER deleted 3 to 4 benign entries per minute "
         "instead of under 1."),
       P("So the paper will say that the feature set matters little for mitigation, and will drop the claim "
         "that the source features \"carry the signal\".")]
st += [P("Why, in theory", "wh"), W("<b>The attack forces its own signature.</b> To hold the table cheaply, each LOFT entry must get "
         "just enough packets to survive, about one per T seconds, and live long for its packet count. So the "
         "per-entry gap between packets and time per packet sit near the timeout for every variant; changing "
         "this means refreshing faster, which multiplies the attacker's cost. That is why the mean gap alone "
         "carries 57 % of the model's split gain and why six flow features detect most attacks."),
       W("<b>Host features generalise.</b> That one host holds many tiny entries is a property of the host, not "
         "of the flow, so it holds for variants never seen in training; hence the source and table features "
         "double the detection of attacks seen by no one."),
       W("<b>Mitigation saturates.</b> A host is blocked after about 50 evictions in 10 s. An attacker with "
         "about 1,700 entries refreshes about 170 of them per second, so even a detector that flags half of them "
         "reaches 50 within a second once FEVER starts at 70 % occupancy. The block time is set by when the "
         "table reaches 70 %, not by the detector's recall, so detectors with different F1 give almost the same "
         "occupancy.")]

st += [P("Q5. LOFT is timing-based: does FL convergence with more controllers affect detection or packet "
         "drops?", "q"),
       P("Not during an attack. It matters only for how fast a new attack is learned.", "a"),
       L("<b>Detection is local and fast.</b> Each controller scores entries with a model it already holds: a "
         "poll every 1 s, 20.8 ms per decision. Training is offline and not in this path."),
       L("<b>There is no convergence problem.</b> Histogram FL builds each tree exactly, so with 3 or 10 "
         "controllers the model equals training on all data in one place. No rounds of averaging are needed."),
       L("<b>More controllers cost communication, not accuracy.</b> Each controller sends 17 features x 256 bins "
         "x 2 sums per tree node, so the total grows linearly. For 3 controllers: 2.6 GB and 38 s."),
       L("<b>Where timing matters:</b> when a new attack appears at one controller, the others stay unprotected "
         "until retraining and redeployment finish. This time to protection, and the packet drops during "
         "it, have not been measured. It is the first proposed experiment.")]
st += [P("Why, in theory", "wh"), W("<b>Two separate timescales.</b> Under attack the table fills in about (0.7 x 3,500) / (2 "
         "attackers x 100 new entries per 7 s), roughly 85 to 90 s, and FEVER reacts within a 1 s poll and a 10 s "
         "window, with a model that does not change during the attack. Training happens before, so it is not in "
         "this loop."),
       W("<b>No stochastic convergence.</b> The number of exchanges is fixed (trees x depth) and each exchange "
         "is an exact sum, whatever the number of controllers K. FedAvg's bounds depend on K, rounds and "
         "heterogeneity; these do not. K changes only the data (better) and the cost: linear in K for the sums, "
         "and K squared for the secure-aggregation masks, which is what sets the time to protection.")]

st += [P("Q6. What is the threat model?", "q"),
       L("The attacker controls one or more hosts, knows the idle timeout and table size, and chooses its "
         "packets, timing and source addresses (own, a pool of 256, or spoofed)."),
       L("Switches and controllers are trusted. Controllers and the aggregator follow the training protocol but "
         "may read what they receive (honest but curious)."),
       L("Each controller's histogram sums are hidden by secure aggregation (pairwise masks): the trained model "
         "was identical bit for bit, at 2.1 % more training time.")]
st += [P("Why, in theory", "wh"), W("A controller's histogram sums describe its traffic, so an aggregator that reads them learns "
         "something about each network. Pairwise masks are random numbers that one controller adds and its "
         "partner subtracts; in the sum they cancel exactly, so the aggregator learns only the total, which is "
         "all the training needs.")]

st += [P("Q7. What if a controller poisons the federated training?", "q"),
       P("We tested it (preregistered). Crude poisoning is caught; hiding an attack only one controller has "
         "seen is not.", "a"),
       *table([["What the malicious controller C1 does", "Effect on the shared detector", "Caught?"],
               ["Sends falsified histogram sums (model poisoning)", "F1 falls to 0", "Yes: a bound check from the "
                "loss function, in the first tree"],
               ["Flips all its labels (data poisoning)", "F1 86.8 to 73.6 %", "Yes: controller C2 rejects the "
                "model"],
               ["Relabels only its Mimic data as benign", "Mimic recall 60.4 to 0.1 %", "No"]],
              [62, 44, 60], "Table 4. Poisoning by one of three controllers."),
       P("On the testbed, the detector with hidden Mimic left the attackers 15.0 % of the table against 4.6 %, "
         "blocked them at 141 s instead of 78 s, and new connections fell from 99 % to 60 %. The honest "
         "controllers cannot notice, because they have no Mimic data to check against. This is a limit of "
         "federated detection in general, and the paper will state it.")]
st += [P("Why, in theory", "wh"), W("<b>Why falsified sums are caught.</b> With the logistic loss every honest row has -1 &lt; g &lt; 1 and "
         "0 &lt; h &lt;= 1/4, so an honest bin sum must satisfy |G| &lt;= N and 0 &lt;= H &lt;= N/4. Sums multiplied "
         "by 10 break this at once."),
       W("<b>Why label flips pass the check.</b> Any labelling of real data gives valid gradients; to the "
         "aggregator a lying controller looks like an honest one with different data."),
       W("<b>Why the targeted lie cannot be caught.</b> An honest controller can test the model only on its own "
         "data. Relabelling Mimic changes the model only where C2 and C3 have no data, so on everything they can "
         "test, the poisoned and the clean model behave the same. The benefit of federation for an attack is "
         "exactly the knowledge the others cannot verify: only C1 knew Mimic, so only C1 can corrupt it.")]

st += [P("Q8. Methodological contributions and feasible directions", "q"),
       P("Contributions the paper can defend:", "a"),
       L("An evaluation by exposure (attacks seen locally, by another controller, by no one) that shows what "
         "federation adds and what it cannot."),
       L("Evidence that weight-averaging FL transfers no knowledge between controllers that see different "
         "attacks, while exact histogram aggregation does."),
       L("A head-to-head testbed comparison of six published LOFT defenses on seven attack types, showing "
         "that the attack type decides the ranking (FTODefender is best on plain attacks and fails on "
         "disguised ones)."),
       L("Measured limits: feature choice matters little once blocking is in place, and a controller can "
         "hide an attack only it has seen."),
       P("Feasible next steps:", "a"),
       L("<b>Time to protection</b> (answers Q5): measure retraining time and packet drops for 3, 6 and 9 "
         "controllers. About a day."),
       L("<b>Fidelity of the baselines</b> (running now): paper-faithful versions of the six defenses and a "
         "check that we reproduce DMS-BTT's published result."),
       L("<b>Defense against hidden attacks</b> (follows Q7): require that an attack label be supported by more "
         "than one controller, and measure what that costs."),
       L("<b>Open attacks:</b> Slow (spoofed, few flows) is stopped by no method, and an attacker that stays "
         "under FEVER's volume limit (EVX) holds 17.7 % of the table.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=18 * mm,
                        bottomMargin=18 * mm, title="FEVER: Answers to the Supervisor's Questions", author="")
doc.build(st)
print(OUT)
