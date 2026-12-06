"""Builds docs/fever_supervisor_update.pdf: a plain-words briefing for the supervisor on where FEVER stands
on 6 December 2026, with the two studies finished since docs/fever_supervisor_briefing.pdf (baselines closer
to their papers, time to protection). Numbers from docs/handoff.md, results/testbed_baselines_pf,
results/ttp and results/testbed_ttp.

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_supervisor_update.py
"""
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fever_supervisor_update.pdf"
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


st = [P("FEVER: Supervisor Briefing, 6 December 2026", "title"),
      P("Where the project stands, and the two studies finished since the last briefing", "sub")]

# ---------------------------------------------------------------- 1
st += [P("1. FEVER in four sentences", "h"),
       P("A switch keeps one rule per conversation in a small flow table (3,500 rules here); a rule is deleted "
         "after 10 s without packets. In a low-rate flow table overflow (LOFT) attack, a host opens many fake "
         "conversations and sends one small packet to each just before its 10 s run out, so the attack rules "
         "stay in the table and normal users are refused. FEVER (1) trains one shared XGBoost detector across "
         "the controllers C1, C2 and C3 by adding their gradient totals, without sharing traffic records, and "
         "(2) when the table is 70 % full, deletes the rules the detector flags and blocks for good any host "
         "that loses many rules in a short time. Every study below was preregistered and approved before any "
         "code or run.")]

# ---------------------------------------------------------------- 2
st += [P("2. The main result (final campaign, 532 testbed runs)", "h"),
       *table([["Measure (T1B traffic, means over attacks)", "FEVER", "Six earlier LOFT defenses"],
               ["Normal flows harmed", "0.011 %", "1.0 % to 5.2 %"],
               ["New connections that succeed", "84.2 %", "21 % to 46 %"],
               ["Attackers' share of the table", "6.8 %", "24 % to 36 %"],
               ["Attackers' share under the disguised attacks Mimic and Aware", "4.9 % and 14.1 %",
                "33 % to 49 %"],
               ["Decision time per check", "20.8 ms", "slower than FEVER"]],
              [84, 34, 48], "Table 1. FEVER against FTMaster, FTOP, FTODefender, FloRa, DMS-BTT and rDefender."),
       P("25 of the 33 preregistered tests were supported. Federated training raised detection of attacks seen "
         "only by another controller from 75.8 % to 90.5 %, and of Mimic from 0.2 % to 60.9 %. At the last "
         "briefing two questions were open: are our versions of the six defenses fair to their papers, and how "
         "long does a controller stay unprotected after another controller first sees a new attack? Both "
         "studies are now finished.")]

# ---------------------------------------------------------------- 3
st += [P("3. Study 1: baselines closer to their papers", "h"),
       SAY("We rebuilt the six defenses closer to their papers and ran them again on the testbed. FEVER still "
           "beats them, and no conclusion of the paper changed. We could not reproduce DMS-BTT's published "
           "numbers in its own setting, and we report that openly."),
       P("3.1 Why we did it", "h2"),
       P("Our first versions of the six defenses differed from the papers in some details, partly because they "
         "were written for a simulator whose rules had no port numbers. A reviewer could say FEVER won against "
         "weakened opponents. So we built a paper-faithful version (-pf) of each:"),
       L("<b>FTMaster-pf:</b> its DDoP and CDD features, models trained on the testbed."),
       L("<b>FTOP-pf:</b> the address and port features its paper lists, state model trained on the testbed."),
       L("<b>FTODefender-pf:</b> its VGFSP and VGFDP features, and without our minimum eviction count before a "
         "block."),
       L("<b>FloRa-pf:</b> its candidate rule as stated. <b>DMS-BTT-pf:</b> its threshold H2 = 0.75, without "
         "our blocklist. <b>rDefender-pf:</b> reacts to each table-full error."),
       P("Two gaps remain and are stated in the paper: FloRa's content score needs packet payloads, and "
         "rDefender deletes rules inside the switch, which needs its hardware."),
       P("3.2 Part C: can we reproduce DMS-BTT's own result?", "h2"),
       P("We ran DMS-BTT's setting (two switches, bigFlows traffic at about 300 packets/s per host, tables of "
         "3,500, the G2 attack, 600 s runs, three seeds). Pa is the attackers' average share of the table."),
       *table([["Defense", "Pa we measured", "Pa in the DMS-BTT paper", "Allowed difference", "Reproduced?"],
               ["No defense", "80.9 %", "60.43 %", "15 points", "No"],
               ["FTOP-pf", "33.8 %", "19.82 %", "10 points", "No"],
               ["DMS-BTT-pf", "32.0 %", "5.25 %", "5 points", "No"]],
              [34, 30, 38, 32, 32], "Table 2. Reproduction of DMS-BTT's Table 6."),
       P("Not reproduced. Even with no defense our attack held 20 points more of the table, so the setting itself "
         "differs, probably in how the traffic is replayed (the paper does not say; our benign rate varied from "
         "204 to 395 packets/s per host). The runs cannot tell whether the gap comes from our implementation or "
         "from the setting. FEVER, rerun as a check, gave the same occupancy as in the campaign (G2 5.21 % "
         "against 5.19 %; Mimic 4.95 % against 4.95 %)."),
       P("3.3 Part D: FEVER against the -pf versions (90 runs)", "h2"),
       P("Same tests as the campaign, on G2, Spoof, Pulse, Mimic and Aware, 15 paired runs per defense. "
         "P1: FEVER harms fewer normal flows. P2: FEVER leaves the attackers a smaller share. P3: more new "
         "connections succeed under FEVER."),
       *table([["Defense", "Normal flows harmed", "Attackers' share", "New connections", "P1", "P2", "P3"],
               ["FEVER", "0.007 %", "6.1 %", "87.8 %", "", "", ""],
               ["FTMaster-pf", "2.1 %", "31.3 %", "30.8 %", "no (p 0.12)", "yes", "yes"],
               ["FTOP-pf", "3.8 %", "34.2 %", "22.5 %", "yes", "yes", "yes"],
               ["FTODefender-pf", "14.7 %", "16.3 %", "0 %", "yes", "no", "yes"],
               ["FloRa-pf", "3.5 %", "32.9 %", "31.8 %", "no (p 0.053)", "yes", "yes"],
               ["DMS-BTT-pf", "2.1 %", "33.0 %", "23.1 %", "yes", "yes", "yes"],
               ["rDefender-pf", "4.7 %", "34.5 %", "23.8 %", "yes", "yes", "yes"]],
              [32, 28, 26, 26, 22, 16, 16], "Table 3. Means over the five attacks; tests after Holm's correction."),
       L("<b>15 of 18 tests supported.</b> The two P1 misses are not reversals: FEVER harmed fewer flows in 11 "
         "and 12 of 15 runs, just short of significance after correction."),
       L("<b>FTODefender-pf is the interesting case.</b> Without our minimum eviction count it held G2 at 0.2 % "
         "(FEVER 4.8 %), but in all 15 runs it started blocking normal hosts about 6 s into the run, before the "
         "attack began (8 to 55 hosts per run). No new connection succeeded in any of its runs. This shows why "
         "our campaign version needed that count, and it answers the fairness question for this defense."),
       L("<b>The -pf versions behave almost like the campaign versions</b> on occupancy (within a few points on "
         "most attacks), so the campaign's conclusions stand.")]

# ---------------------------------------------------------------- 4
st += [P("4. Study 2: time to protection", "h"),
       SAY("Retraining the shared detector takes about half a minute and loading it into the controller under "
           "50 ms, so the machinery is fast. But one or two minutes of a new attack is not enough to learn it: "
           "only C1's full recording, several minutes of attack, protected the other controllers. Federation "
           "saves the others from recording the attack themselves; it does not make protection instant."),
       P("4.1 The question", "h2"),
       P("Suppose a new attack (here Mimic) appears first at C1. C3 has never seen it. How long until C3 is "
         "protected? That time has three parts: C1 records and labels some of the attack, the controllers "
         "retrain together, and C3 loads the new model. We measured the last two directly and varied the "
         "first."),
       P("4.2 What we did", "h2"),
       L("Trained the federated detector six times, giving it only the first 0, 15, 30, 60 or 120 s of C1's "
         "first Mimic recording, or all three of C1's recordings (about 750 s of attack, the model FEVER uses). "
         "Everything else unchanged. The full model came out identical to FEVER's (check G0 passed)."),
       L("Ran each model on the testbed against Mimic (3 seeds each, 300 s runs, attack from 50 s)."),
       L("Added one run type that starts with no Mimic knowledge and loads the 60 s model at 100 s, 50 s into "
         "the attack, as a controller would when an update arrives."),
       *table([["Mimic given to training", "Training time", "Mimic caught (offline)", "Attackers' share (testbed)",
                "New connections", "First attacker blocked"],
               ["None", "33 s", "0.2 %", "13.0 %", "67 %", "126 s"],
               ["15 s", "33 s", "0.2 %", "not run", "", ""],
               ["30 s", "30 s", "0.4 %", "13.0 %", "67 %", "126 s"],
               ["60 s", "32 s", "3.6 %", "13.9 %", "60 %", "133 s"],
               ["120 s", "32 s", "15.8 %", "12.5 %", "68 %", "124 s"],
               ["All (about 750 s, FEVER)", "37 s", "60.9 %", "4.0 %", "99 %", "71 s"],
               ["None, then 60 s model loaded at 100 s", "", "", "13.5 %", "65 %", "128 s"]],
              [40, 20, 26, 30, 24, 26], "Table 4. Time to protection. Block times count from the start of the "
              "attack; means over 3 seeds."),
       P("4.3 What came out", "h2"),
       L("<b>Supported:</b> with no Mimic in training, Mimic is missed (0.2 %), and the attackers keep 13.0 % of "
         "the table against 4.0 % with the full model."),
       L("<b>Not supported:</b> 60 s of Mimic would be enough (it reached 3.6 %, we required 48.7 %); the 60 s "
         "model would protect about as well as the full one (13.9 % against 4.0 %); loading it would block the "
         "attackers within 60 s (it took 73 to 85 s, about when the eviction rule blocks them anyway)."),
       L("Model load took at most 48 ms per switch. No normal host was blocked in any of the 18 runs, and no "
         "run had to be repeated."),
       P("<b>What it means.</b> The time to protection is set by how much of a new attack the first controller "
         "must record and label, here several minutes, not by training or loading. We did not measure how long "
         "labelling takes in practice. The paper now says this in Section VI-I and in the discussion.")]

# ---------------------------------------------------------------- 5
st += [PageBreak(), P("5. All studies at a glance", "h"),
       *table([["Study", "Question", "Answer"],
               ["Final campaign (532 runs)", "Does FEVER beat six LOFT defenses on seven attacks?",
                "Yes on most: 25 of 33 tests; not against FTODefender on plain G2, not on Slow and EVX"],
               ["More attackers (4 and 8)", "Does it hold with more attackers?", "Yes against FTMaster and "
                "DMS-BTT, not against FTODefender"],
               ["Flash crowds (two rounds, ten more seeds)", "Does FEVER block normal crowds?", "Spread crowds: no. "
                "One host with a sudden crowd: blocked in 11 of 13 runs"],
               ["Keep-alive rule (FEVER-K)", "Can a block rule spare that host?", "Spares it in all 9 crowd runs; "
                "weaker on EVX"],
               ["New-flow attacker", "What if the attacker opens new flows instead of refreshing?", "FEVER blocks "
                "it within 65-70 s; FEVER-K holds it near 6-7 % without blocking"],
               ["Settings sensitivity (90 runs)", "Do FEVER's thresholds matter?", "Little; 17 of 18 pass "
                "(an 80 % trigger fails on Mimic)"],
               ["Secure aggregation", "Can training hide each controller's totals?", "Yes, identical model, "
                "2.1 % more time"],
               ["Features", "Which of the 17 features are needed?", "Host features double unseen-attack detection; "
                "protection barely changes"],
               ["Poisoning", "What if one controller cheats?", "False totals and flipped labels are caught; hiding "
                "an attack only it saw is not"],
               ["Baselines closer to papers (99 runs)", "Were our baselines fair?", "Yes, conclusions unchanged; "
                "DMS-BTT's numbers not reproduced"],
               ["Time to protection (18 runs)", "How soon are others protected?", "Training and load take "
                "seconds; learning needs minutes of recorded attack"]],
              [42, 56, 68], "Table 5. Studies and their answers.")]

# ---------------------------------------------------------------- 6
st += [P("6. Weak points she may ask about", "h"),
       L("<b>Slow is stopped by no method,</b> FEVER included, and EVX (an attacker that stays under FEVER's "
         "volume limit) keeps 17.7 % of the table."),
       L("<b>FTODefender beats FEVER on plain G2</b> (0.3 % against 4.8 %) in both forms; the paper-faithful "
         "form also blocks normal hosts."),
       L("<b>One host with a sudden crowd</b> of real users is blocked in most runs; FEVER-K avoids it at some "
         "cost on EVX."),
       L("<b>DMS-BTT's published result was not reproduced;</b> we cannot say whether the cause is our code or "
         "the setting."),
       L("<b>Protection against a new attack is not fast:</b> several minutes of recorded attack are needed."),
       L("<b>A cheating controller can hide an attack only it has seen;</b> no check can catch this without a "
         "second controller that has seen it."),
       L("<b>The federated model is not identical to central training</b> (F1 86.8 % against 86.5 %, from where "
         "the bin edges fall); the paper does not call it identical.")]

# ---------------------------------------------------------------- 7
st += [P("7. Where things are, and options for the next step", "h"),
       L("<b>Paper:</b> 12 pages, IEEE format, with both new studies (Sections VI-B and VI-I); no venue chosen. "
         "All results are committed with their preregistrations, and every run is kept."),
       L("<b>Options to discuss:</b> add the LOFT papers not yet in related work (LOFTGuard, ALFO-Guard, DT-LRoD, "
         "LRFTO-ADMS, MWD-CFM, NER-SAGE); time to protection with 6 and 9 controllers; a "
         "packet-level monitor to compare with FTShield; a larger topology; a venue.")]

# ---------------------------------------------------------------- cheat sheet
st += [P("One sentence per likely question", "h"),
       *table([["Question", "Answer"],
               ["What is new since last time?", "Two finished studies: fairer baselines, and how long until a "
                "new attack is learned."],
               ["Were the baselines fair?", "We rebuilt all six closer to their papers; FEVER still wins 15 of 18 "
                "tests and no conclusion changed."],
               ["Why not reproduce DMS-BTT?", "We tried in its own setting and could not; even with no defense the "
                "attack held 81 % against the paper's 60 %, so the setting differs."],
               ["Is FTODefender better?", "On plain G2 yes; on the disguised attacks it is not, and its faithful version "
                "blocks normal hosts before the attack starts."],
               ["How fast is federation?", "Retraining 30-37 s, loading under 50 ms per switch."],
               ["How soon is a new attack stopped elsewhere?", "Only after the first controller has recorded "
                "minutes of it; 60 or 120 s was not enough."],
               ["Then what does federation buy?", "The other controllers do not have to see and record the attack "
                "themselves: Mimic share 13.0 % without, 4.0 % with."],
               ["Biggest remaining weakness?", "Slow and EVX are not stopped well, and a cheating controller can "
                "hide an attack only it has seen."],
               ["What next?", "Related-work additions, more controllers, a packet-level monitor, or a venue; her "
                "choice."]],
              [50, 116], "Table 6. Quick answers.")]

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=18 * mm,
                        bottomMargin=18 * mm, title="FEVER: Supervisor Briefing, 6 December 2026", author="")
doc.build(st)
print(OUT)
