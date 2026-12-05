"""Builds docs/fever_supervisor_briefing.pdf: a plain-words briefing on the supervisor's questions, with
what to say for each and the evidence behind it. Numbers as in docs/fever_supervisor_answers.pdf
(paper/main.tex, results/testbed_prereg_final, results/features, results/testbed_features,
results/poisoning, results/testbed_poison); paper features from "Other Paper/M Sc Paper".

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_supervisor_briefing.py
"""
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fever_supervisor_briefing.pdf"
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
    "h2": ParagraphStyle("h2", fontName="LS-B", fontSize=11, leading=14, spaceBefore=6, spaceAfter=3,
                         keepWithNext=1),
    "p": ParagraphStyle("p", fontName="LS", fontSize=11, leading=15, spaceAfter=4, alignment=4),
    "li": ParagraphStyle("li", fontName="LS", fontSize=11, leading=15, spaceAfter=2, leftIndent=14,
                         bulletIndent=4, alignment=4),
    "say": ParagraphStyle("say", fontName="LS-I", fontSize=11, leading=15, spaceBefore=4, spaceAfter=6,
                          alignment=4, leftIndent=8, borderPadding=(4, 4, 4, 4), borderColor=colors.black,
                          borderWidth=0.6),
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


def SAY(t):
    """What to say, in one or two sentences."""
    return Paragraph("<b>Say:</b> " + fix(t), S["say"])


def table(rows, widths, cap):
    t = Table([[Paragraph(fix(c), S["cell"]) for c in r] for r in rows], colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return [KeepTogether([P(cap, "cap"), t]), Spacer(1, 4)]


st = [P("FEVER: Briefing on the Supervisor's Questions", "title"),
      P("What to say for each question, and the evidence behind it, in plain words", "sub")]

# ---------------------------------------------------------------- 0
st += [P("0. FEVER in four sentences", "h"),
       P("A switch keeps one rule per conversation in a small flow table (3,500 rules here); a rule is deleted "
         "after 10 s without packets. In a LOFT attack, a host opens many fake conversations and sends one small "
         "packet to each just before its 10 s run out, so about 170 packets per second keep half the table full "
         "and normal users are refused. FEVER (1) trains one shared detector across the controllers C1, C2 and C3 "
         "without sharing their traffic records, and (2) when the table is 70 % full, deletes the attacking "
         "host's rules and blocks that host for good at its port. The last page gives one sentence per question "
         "for quick use.")]

# ---------------------------------------------------------------- attacks
st += [P("The attack types used in our tests", "h"),
       P("Every attack is a LOFT attack: the attacker opens new fake conversations in bursts and refreshes each "
         "one with a small packet before its 10 s idle timeout, so the rules stay in the table. The types differ "
         "in how many rules they open per burst, how long they wait between bursts, how big their packets are, and "
         "which source addresses they use (loftbench/config.py). G1 to G3 are the three attack strengths of the "
         "DMS-BTT paper; the others are our own variants."),
       *table([["Name", "What it does, in plain words", "Source addresses", "New rules per burst; gap",
                "Seen in training by"],
               ["G1", "Plain LOFT, weakest of DMS-BTT's three strengths", "pool of 256", "75; 5-8.5 s", "C1"],
               ["G2", "Plain LOFT with tiny (64-byte) packets, the classic form", "the attacker's own", "100; "
                "5.5-9 s", "C2"],
               ["G3", "Plain LOFT, strongest of DMS-BTT's three strengths", "pool of 256", "125; 6-9.5 s", "C3"],
               ["Mimic", "Disguised: normal packet sizes and 1-3 packets per refresh, so each rule looks like a "
                "normal small conversation", "pool of 256", "100; 6-9.5 s", "C1"],
               ["Spoof", "Plain LOFT with forged source addresses, so no single host seems to hold many rules",
                "random forged", "100; 5.5-9 s", "C2"],
               ["Pulse", "Attacks for 60 s, pauses for 30 s, and repeats, with large bursts", "the attacker's own", "300; "
                "5-8 s", "C3"],
               ["Slow", "Fills the table slowly with few rules, normal sizes and forged addresses", "random forged",
                "45; 8-9.8 s", "nobody"],
               ["Aware", "Knows the defenses: refreshes often (every 2-3 s) with normal sizes, tuned against our "
                "earlier defenses", "pool of 256", "100; 2-3 s (at most 1,700 rules)", "nobody"],
               ["EVX", "Stays just under FEVER's volume limit by holding at most 628 rules per attacker",
                "the attacker's own", "100; 5.5-9 s (at most 628 rules)", "nobody (held out)"]],
              [14, 66, 26, 30, 30], "Table 0. The attack types. The tests use seven: G2, Spoof, Pulse, Mimic, "
              "Aware, Slow and EVX."),
       P("<b>Why several types matter.</b> Earlier LOFT papers test one attack shape (tiny packets, one packet "
         "per refresh, one source) at several strengths, like G1 to G3. The other types change exactly what "
         "their detectors look at: packet size (Mimic, Slow, Aware), the source address (Spoof, Slow), timing "
         "(Pulse, Aware) and volume (EVX). The \"seen in training by\" column gives the three groups used "
         "throughout: attacks a controller has seen itself, attacks only another controller has seen, and "
         "attacks nobody has seen.")]

# ---------------------------------------------------------------- 1
st += [P("1. Is FEVER only federated learning with different inputs? Is federation really needed?", "h"),
       SAY("Partly yes: the method and the features are known. What is new is the measurement. Federation is "
           "needed when the controllers see different attacks and cannot pool their traffic data. Then it lets a "
           "controller recognise an attack only another controller has seen; if all data can be collected in "
           "one place, central training gives the same result."),
       *table([["C3's detector (C3 never saw Mimic)", "Mimic caught", "Attackers' table share (testbed)",
                "New connections that succeed"],
               ["Trained alone", "0.2 %", "15.7 %", "63 %"],
               ["Trained with C1 and C2 (FEVER)", "60.9 %", "4.9 %", "98 %"]],
              [56, 26, 46, 38], "Table 1. What federation gives a controller for an attack it has never seen."),
       *table([["Situation", "Does federation help?"],
               ["The controller has seen the attack itself", "No, training alone is enough"],
               ["Only another controller has seen it", "Yes, a lot (0.2 % to 60.9 % on Mimic)"],
               ["No controller has seen it", "Little (19.6 % caught)"],
               ["All data can be put in one place", "No, central training is as good (61.1 % on Mimic)"]],
              [80, 86], "Table 2. Where federation matters.")]

# ---------------------------------------------------------------- 2
st += [P("2. How FEVER's federated training works (lossless federated XGBoost)", "h"),
       P("The detector is XGBoost: many small decision trees, each a list of yes/no questions such as \"is the "
         "gap between packets at least 8 s?\". The controllers build every tree together:"),
       L("<b>Agree on bins.</b> Each feature is cut into 256 bins with the same edges everywhere; only counts "
         "are shared to find the edges."),
       L("<b>Score own rows.</b> Each controller computes for each of its rows g = p - y (how wrong the "
         "prediction is) and h = p(1 - p) (how unsure it is)."),
       L("<b>Send totals.</b> For each feature and bin, it sends the sum of g and the sum of h, hidden by "
         "secure-aggregation masks. The aggregator adds the three controllers' totals."),
       L("<b>Same split everywhere.</b> From the added totals every controller computes the best question "
         "(gain = G<sub>L</sub><super>2</super>/(H<sub>L</sub>+1) + G<sub>R</sub><super>2</super>/(H<sub>R</sub>+1) "
         "- G<super>2</super>/(H+1)) and gets the same answer. Leaves get the value -G/(H+1) x 0.1."),
       L("<b>Repeat</b> down to depth 6, and for 300 trees. All three controllers end with the same model and "
         "use it locally."),
       *table([["Bin of \"gap between packets\"", "0-2 s", "2-5 s", "5-8 s", "8-10 s"],
               ["Sum of g at C1 (10 Mimic rows at 8-10 s)", "+2", "0", "0", "-5"],
               ["Sum of g at C3 (no attack rows)", "+3", "+2", "+1", "0"],
               ["<b>Added total</b>", "<b>+5</b>", "<b>+2</b>", "<b>+1</b>", "<b>-5</b>"]],
              [70, 24, 24, 24, 24], "Table 3. Worked example: the best question becomes \"gap at least 8 s?\" "
              "(gain 18.7), and C3 learns it although it has no Mimic row."),
       P("<b>Why it is lossless:</b> the split and the leaf value use the data only through the totals, and the "
         "sum of the three controllers' totals is exactly the total of the pooled data. Nothing is averaged. The "
         "only possible difference from central training is where the bin edges fall (F1 86.8 % against 86.5 %).")]

# ---------------------------------------------------------------- 3
st += [P("3. Why can existing solutions not be used directly for LOFT?", "h"),
       SAY("Federated attack detectors need packet details a switch does not report, average away the knowledge "
           "only one controller has, and stop at detection, while LOFT needs blocking. Existing LOFT defenses run "
           "on one controller, learned one attack shape, and fail on disguised attacks."),
       P("3.1 Why not FedAvg?", "h2"),
       P("FedAvg lets each controller train its own model and then averages the models. Only C1 knows Mimic, "
         "so two models out of three say \"normal\" and the average says \"normal\", like asking three doctors "
         "when only one has seen a rare disease. Averaging works when participants see similar data; in LOFT "
         "each controller sees different attacks, the worst case. FedAvg also needs a model with weights (we "
         "used a small neural network); decision trees cannot be averaged."),
       *table([["Training", "Mimic caught", "Attacks seen only by another controller: caught", "F1"],
               ["Each controller alone", "0.2 %", "75.8 %", "78.4 %"],
               ["FedAvg", "0.1 %", "70.7 %", "74.7 %"],
               ["FedProx", "1.1 %", "71.4 %", "75.9 %"],
               ["Trees vote (federated bagging)", "0.1 %", "75.8 %", "78.5 %"],
               ["FEVER (adding totals)", "60.9 %", "90.5 %", "86.8 %"]],
              [56, 24, 66, 20], "Table 4. Common federated methods against FEVER's, on the same data."),
       P("3.2 Detection alone does not stop LOFT", "h2"),
       P("A deleted attack rule comes back with the attacker's next small packet, within 10 s, at no extra cost. "
         "Detection without blocking left the attackers 23 % to 35 % of the table. Only blocking the host ends "
         "the attack."),
       P("3.3 Existing LOFT defenses", "h2"),
       P("FTMaster, FTOP, FTODefender, FloRa, DMS-BTT and rDefender each learn from one network and are tested "
         "on one attack shape (tiny packets, one per refresh, one source) at several strengths. Against Mimic "
         "and Aware, which use normal packet sizes and many addresses, all six left the attackers 33 % to 49 % "
         "of the table, about as much as no defense; FEVER left 4.9 % and 14.1 %. Be fair: on plain attacks "
         "FTODefender is better than FEVER (G2: 0.3 % against 4.8 %). The claim is that FEVER is the only one "
         "that holds up on every attack type. Our reimplementations differ from the papers in some details; "
         "a study of versions closer to the papers is running now.")]

# ---------------------------------------------------------------- 4
st += [P("4. Packet-level features and what a switch can report", "h"),
       SAY("Many federated detectors are trained on datasets such as CICIDS2017 or CIC-DDoS2019, whose features "
           "come from every packet. A standard OpenFlow switch reports only per-rule totals, so those features "
           "are not available at the controller. FEVER uses no packet-level features."),
       *table([["What an OpenFlow 1.3 switch reports", "Contents", "FEVER uses"],
               ["Flow statistics (polled every 1 s)", "per rule: packet count, byte count, age, match fields "
                "(addresses, ports, protocol), timeouts", "counts, age, source address"],
               ["Table statistics", "active rules, lookups, matches; table size", "occupancy"],
               ["Packet-In", "the first packet of a new flow", "only to install the rule and note its host"],
               ["Flow-Removed, table-full error, port status", "events", "no"],
               ["Port, queue, meter statistics", "traffic per port, not per conversation", "no"]],
              [52, 78, 36], "Table 5. What the controller can see."),
       *table([["Packet-level feature in federated detectors", "Why OpenFlow cannot give it"],
               ["Time between individual packets (min, max, spread)", "no timestamp per packet"],
               ["Packet-size spread", "only total bytes are kept"],
               ["TCP flag counts, header lengths, TTL", "seen only in the first packet"],
               ["Forward and backward split", "each direction is a separate rule"],
               ["Payload content", "never sent to the controller"]],
              [86, 80], "Table 6. What is missing."),
       P("<b>Did earlier LOFT papers use packet-level features?</b> Mostly no. FTMaster, FTOP, FTODefender, "
         "SFTO-Guard, Zeng et al. (2024) and DMS-BTT use flow-table counters, like FEVER; rDefender uses no "
         "learned features. FloRa partly uses payload (a content relevance score from payload size and entropy). "
         "FTShield (ESWA 2025) uses per-packet features (packet length, TTL, gaps between packets) computed "
         "inside a programmable P4 Tofino switch, and argues that flow-level features miss packet-level "
         "information. We could not compare with FTShield, because it needs that hardware."),
       P("<b>Could we add a monitor?</b> Our Open vSwitch can mirror every packet to a monitor port, which would "
         "give packet-level features. Sampling (sFlow, IPFIX) is not enough: an attack rule gets one packet "
         "every 5-9 s, so at 1 in 100 it is sampled about once in 10 minutes. Full mirroring doubles the traffic "
         "and changes FEVER's claim of running on any standard OpenFlow switch. It is a possible future study.")]

# ---------------------------------------------------------------- 5
st += [P("5. The 17 features: basis, alternatives and impact", "h"),
       SAY("The features follow three rules: measurable by a standard OpenFlow controller, used by earlier "
           "LOFT defenses, and tied to how the attack works. Other sets can be used; the feature set mainly "
           "changes the detection of new attacks and false alarms, and only slightly the protection of the "
           "switch."),
       L("<b>Per rule (11):</b> packets, bytes, age, mean packet size, packet rate, mean time per packet, "
         "packets since the last check, idle checks, share of active checks, mean and spread of the gaps "
         "between counter changes."),
       L("<b>Per source host (3):</b> rules it holds, rules it added recently, share of its rules with very few "
         "packets."),
       L("<b>Per table (3):</b> occupancy, installation rate, mean time per packet over all rules."),
       *table([["Basis", "Features"],
               ["Earlier LOFT papers", "packets, bytes, age (FTMaster, DMS-BTT, SFTO-Guard, Zeng et al.); mean "
                "size (FTMaster MPS, DMS-BTT Sizep); mean time per packet (FTMaster MPIT, DMS-BTT PIT); rate "
                "(FloRa PAF); spread (Zeng et al.); occupancy and table mean (DMS-BTT FN, APIT)"],
               ["How the attack works", "idleness features (one packet just before each timeout); host features "
                "(one host holds many nearly empty rules, true for any disguise); installation rate"]],
              [40, 126], "Table 7. Where the features come from."),
       P("The features were designed by hand, not chosen by a formal method (FloRa and FTShield use one). They "
         "were tested afterwards in a preregistered feature study:"),
       *table([["Feature set", "F1", "Unseen attacks caught", "Mimic caught", "Normal rules flagged",
                "Attackers' share, testbed (Mimic)"],
               ["All 17 (FEVER)", "86.8 %", "19.6 %", "60.9 %", "0.72 %", "5.35 %"],
               ["Without the 3 host features", "83.9 %", "8.8 %", "46.7 %", "0.25 %", "7.64 %"],
               ["6 standard DDoS features", "83.2 %", "10.2 %", "61.1 %", "0.14 %", "5.63 %"]],
              [42, 16, 28, 22, 26, 32], "Table 8. The feature study."),
       L("The host features double the detection of attacks nobody has seen, at the cost of more false alarms."),
       L("Every version blocked every attacker on the testbed. The attack must send about one packet per rule "
         "just before each timeout, so the mean gap alone carries 57 % of the model's decisions; and FEVER blocks "
         "a host after about 50 deletions in 10 s, which even a weaker detector reaches within a second."),
       L("So the paper drops the claim that the host features are what makes FEVER work.")]

# ---------------------------------------------------------------- 6
st += [P("6. Timing: does federated training with more controllers slow detection?", "h"),
       SAY("No. Detection uses a model each controller already holds (a check every 1 s, 20.8 ms per decision); "
           "training happens beforehand. Adding totals is exact, so there is no convergence problem; more "
           "controllers only mean more messages."),
       P("Training for 3 controllers sent 2.6 GB and took 38 s; the amount grows in proportion to the number of "
         "controllers. Not yet measured: how long the other controllers stay unprotected after a new attack "
         "appears at one controller. That is the first proposed experiment.")]

# ---------------------------------------------------------------- 7
st += [P("7. Threat model", "h"),
       SAY("The attacker controls one or more hosts, knows the 10 s timeout and the table size, and chooses its "
           "refresh timing, packet sizes and source addresses, including forged ones. Switches and controllers "
           "are trusted; during training the controllers and the aggregator are honest but curious, and secure "
           "aggregation hides each controller's totals."),
       L("<b>Attacker's options</b> (the seven attacks): tiny packets (G2), normal-looking packets and 256 "
         "addresses (Mimic), forged addresses (Spoof, Slow), on/off bursts (Pulse), knowledge of FEVER (Aware), "
         "staying just under FEVER's volume limit (EVX)."),
       L("<b>Cannot:</b> reach switches, controllers or the control channel, or see other controllers' data."),
       L("<b>Out of scope:</b> a compromised switch or controller, high-rate floods, attacks on the controller's "
         "CPU."),
       L("<b>Privacy:</b> with secure aggregation the model came out exactly the same, at 2.1 % more training "
         "time.")]

# ---------------------------------------------------------------- 8
st += [P("8. Poisoning: what if a controller cheats?", "h"),
       SAY("We tested one dishonest controller out of three. False totals are caught by a bound check, and "
           "flipping all labels is caught when another controller tests the model; but hiding an attack that "
           "only the cheater has seen cannot be detected, because the others have no data to check it against."),
       *table([["What C1 does", "Effect", "Caught?"],
               ["Sends false totals (model poisoning)", "detector stops working", "Yes: bound check, first tree"],
               ["Flips all its labels", "F1 86.8 % to 73.6 %", "Yes: C2 rejects the model"],
               ["Relabels only its Mimic data as normal", "Mimic caught 60.4 % to 0.1 %", "No"]],
              [60, 48, 58], "Table 9. The poisoning study."),
       P("On the testbed, the hidden Mimic raised the attackers' share from 4.6 % to 15.0 %, delayed the first "
         "block from 78 s to 141 s, and cut successful new connections from 99 % to 60 %."),
       P("8.1 What can be done, in theory", "h2"),
       L("<b>Force messages to come from real data.</b> Honest totals obey rules from the loss function: "
         "|G| &lt;= N and 0 &lt;= H &lt;= N/4 per bin, equal totals across features, children adding up to their "
         "parent. A cheater who obeys them can only lie about labels, so model poisoning is reduced to data "
         "poisoning. The first rules are in our code; the parent-child rule could be added."),
       L("<b>Bounded damage.</b> Since |g| &lt; 1, a cheater can move a leaf only in proportion to its share of "
         "the rows in that leaf. Where honest controllers hold most data the effect is small; where only the "
         "cheater has data, it decides alone."),
       L("<b>Checks with privacy.</b> With secure aggregation the aggregator cannot read one controller's "
         "totals, so our bound check was tested without masks. Commitments and zero-knowledge proofs could let "
         "each controller prove its message is correct without revealing it, and would show later who lied. "
         "Not built."),
       L("<b>Robust averaging (median, trimmed mean) does not help:</b> it assumes honest participants look "
         "alike, but in LOFT the one controller that knows an attack is the outlier, so its true knowledge "
         "would be thrown away like a lie."),
       L("<b>The limit:</b> knowledge only one controller has cannot be verified by anyone else. Either trust it "
         "(keep federation's benefit, accept the risk) or require two controllers to agree (safe, but lose the "
         "benefit). A middle path is to trust now and audit later, when another controller sees the attack.")]

# ---------------------------------------------------------------- 9
st += [P("9. Contributions and next steps", "h"),
       L("<b>Contributions:</b> evaluating defenses by who has seen each attack; evidence that averaging-based "
         "federated learning passes on almost no knowledge between controllers that see different attacks, while "
         "adding totals does; a testbed comparison of six LOFT defenses on seven attack types; measured limits "
         "(feature choice, hidden attacks)."),
       L("<b>Running now:</b> versions of the six defenses closer to their papers, and a check that we reproduce "
         "DMS-BTT's published result."),
       L("<b>Proposed:</b> time to protection for 3, 6 and 9 controllers; a two-controller agreement rule "
         "against hidden attacks; optionally a packet-level monitor study."),
       L("<b>Unsolved:</b> Slow is stopped by no method, and EVX holds 17.7 % of the table under FEVER.")]

# ---------------------------------------------------------------- cheat sheet
st += [PageBreak(), P("One sentence per question", "h"),
       *table([["Question", "Answer"],
               ["Is FEVER only FL with new inputs?", "The method and features are known; new is showing which FL "
                "passes an attack from the controller that saw it to the others, and how much that protects the "
                "switch."],
               ["Is federation needed?", "Yes when controllers see different attacks and cannot pool data: Mimic "
                "caught 0.2 % alone, 60.9 % federated."],
               ["Why not FedAvg?", "Averaging outvotes the one controller that knows an attack: Mimic 0.1 %."],
               ["Why not existing FL detectors?", "They need packet details a switch does not report, average "
                "away rare knowledge, and only detect."],
               ["Why not existing LOFT defenses?", "One controller, one attack shape: 33-49 % of the table lost "
                "to Mimic and Aware, against 4.9 % and 14.1 % with FEVER."],
               ["Packet-level features?", "FEVER uses none; a standard switch reports only per-rule totals. "
                "FTShield uses them with a P4 switch."],
               ["Basis of the 17 features?", "Measurable by OpenFlow, used by earlier LOFT papers, tied to the "
                "attack's idle rhythm and to the attacking host."],
               ["Impact of the features?", "Host features double detection of unseen attacks; protection changes "
                "little because blocking makes up for errors."],
               ["Timing?", "Detection is local with a ready model; training is exact and done beforehand."],
               ["Threat model?", "Hosts that know timeout and table size and choose timing, sizes and addresses; "
                "trusted switches and controllers; honest-but-curious training with secure aggregation."],
               ["Poisoning?", "False totals and flipped labels are caught; hiding an attack only the cheater saw "
                "is not, and no check can catch it."]],
              [50, 116], "Table 10. Quick answers.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=18 * mm,
                        bottomMargin=18 * mm, title="FEVER: Briefing on the Supervisor's Questions", author="")
doc.build(st)
print(OUT)
