"""Builds docs/fl_sdn_papers.pdf: papers that use federated learning for attack detection in SDN, found on
6 December 2026 by web search and Crossref queries. Every DOI was checked on Crossref; each entry is
described from its abstract (Crossref or Semantic Scholar), not from the full text.

    PYTHONPATH=. ~/.venvs/loft/bin/python docs/build_fl_sdn_papers.py
"""
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

OUT = "docs/fl_sdn_papers.pdf"
FD = "/usr/share/fonts/truetype/liberation/"
for n, f in (("LS", "LiberationSerif-Regular.ttf"), ("LS-B", "LiberationSerif-Bold.ttf"),
             ("LS-I", "LiberationSerif-Italic.ttf"), ("LS-BI", "LiberationSerif-BoldItalic.ttf")):
    pdfmetrics.registerFont(TTFont(n, FD + f))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I", boldItalic="LS-BI")

S = {
    "title": ParagraphStyle("title", fontName="LS-B", fontSize=14, leading=18, alignment=1, spaceAfter=4),
    "sub": ParagraphStyle("sub", fontName="LS-I", fontSize=10.5, leading=13, alignment=1, spaceAfter=10),
    "h": ParagraphStyle("h", fontName="LS-B", fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=4,
                        keepWithNext=1),
    "p": ParagraphStyle("p", fontName="LS", fontSize=11, leading=15, spaceAfter=4, alignment=4),
    "li": ParagraphStyle("li", fontName="LS", fontSize=11, leading=15, spaceAfter=2, leftIndent=14,
                         bulletIndent=4, alignment=4),
    "say": ParagraphStyle("say", fontName="LS-I", fontSize=11, leading=15, spaceBefore=4, spaceAfter=6,
                          alignment=4, leftIndent=8, borderPadding=(4, 4, 4, 4), borderColor=colors.black,
                          borderWidth=0.6),
    "cell": ParagraphStyle("cell", fontName="LS", fontSize=8.8, leading=10.6),
    "cap": ParagraphStyle("cap", fontName="LS", fontSize=10, leading=12.5, alignment=1, spaceBefore=3,
                          spaceAfter=6),
    "ref": ParagraphStyle("ref", fontName="LS", fontSize=9, leading=11, spaceAfter=1.5, leftIndent=18,
                          firstLineIndent=-18),
}


def fix(t):
    return re.sub(r"(\d) (%|s\b|ms\b|MB\b)", r"\1&nbsp;\2", t)


def P(t, s="p"):
    return Paragraph(fix(t), S[s])


def L(t):
    return Paragraph(fix(t), S["li"], bulletText="•")


# key: (authors, title, venue, year, DOI)
REFS = {
    "fotse": ("Fotse, Tchendji, Velempini", "Federated learning based DDoS attacks detection in "
              "large scale software-defined network", "IEEE Transactions on Computers", 2025, "10.1109/TC.2024.3474180"),
    "alkhamisi": ("Alkhamisi, Katib, Buhari", "Federated learning-based security attack detection for "
                  "multi-controller software-defined networks", "Algorithms", 2024, "10.3390/a17070290"),
    "ali": ("Ali et al.", "Low rate DDoS detection using weighted federated learning in SDN control plane in IoT "
            "network", "Applied Sciences", 2023, "10.3390/app13031431"),
    "houda": ("Houda, Hafid, Khoukhi", "MiTFed: a privacy preserving collaborative network attack "
              "mitigation framework based on federated learning using SDN and blockchain", "IEEE Transactions on "
              "Network Science and Engineering", 2023, "10.1109/TNSE.2023.3237367"),
    "yin": ("Yin et al.", "Trusted multi-domain DDoS detection based on federated learning", "Sensors", 2022,
            "10.3390/s22207753"),
    "dimolianis": ("Dimolianis, Kalogeras, Kostopoulos, Maglaris", "DDoS attack detection via "
                   "privacy-aware federated learning and collaborative mitigation in multi-domain cyber "
                   "infrastructures", "IEEE CloudNet", 2022, "10.1109/CloudNet55617.2022.9978815"),
    "yao": ("Yao, Guinko", "Detecting DDoS attacks in SDN networks using federated learning with deep neural "
            "networks", "Conference on Innovation in Clouds, Internet and Networks (ICIN)", 2026,
            "10.1109/ICIN69025.2026.11481850"),
    "mateus": ("Mateus, Zodi, Bagula", "Federated learning-based solution for DDoS detection in SDN", "ICNC", 2024,
               "10.1109/ICNC59896.2024.10556115"),
    "amrani": ("Amrani, Elhachmi, Kobbane", "Federated learning for DDoS attack detection in SDN: a "
               "privacy-preserving approach", "WINCOM", 2025, "10.1109/WINCOM65874.2025.11313437"),
    "zhou": ("Zhou, Mao, Chen et al.", "A DDoS attack detection method combining federated learning and hybrid deep "
             "learning in software-defined networking", "The Computer Journal", 2025, "10.1093/comjnl/bxaf049"),
    "rohith": ("Rohith et al.", "A federated deep learning approach for SDN security with quantum optimized feature "
               "selection and hybrid MSDC net architecture", "Scientific Reports", 2026, "10.1038/s41598-026-37289-1"),
    "amin": ("Amin et al.", "An efficient federated learning based defense mechanism for software defined network "
             "cyber threats through machine learning models", "Scientific Reports", 2025,
             "10.1038/s41598-025-25345-1"),
    "shamim1": ("Shamim, Kodera, Ali, Nogami", "An explainable federated intrusion detection framework for SDN using "
                "distributed key generation and threshold homomorphic encryption", "Sensors", 2026,
                "10.3390/s26175337"),
    "shamim2": ("Shamim, Kodera, Ali et al.", "A secure and privacy-preserving federated learning-based intrusion "
                "detection system for SDN networks using homomorphic encryption", "IEEE Access", 2026,
                "10.1109/ACCESS.2026.3691160"),
    "fedadapt": ("Mateus, Zodi, Bagula", "FedAdapt++: plane-consistent federated learning for SDN-IoT anomaly "
                 "detection", "IEEE SMARTCOMP", 2026, "10.1109/SMARTCOMP69968.2026.00027"),
    "yeboah": ("Yeboah, Ouarnoughi, Alsbakhi et al.", "Collaborative SDN controllers for IoT intrusion detection "
               "using federated learning", "International Conference on Smart Mobility", 2026,
               "10.1109/SM69703.2026.11614105"),
    "ulnet": ("Tran", "ULNet: federated unlearning for SDN control-plane anomaly detection", "IEEE Networking "
              "Letters", 2026, "10.1109/LNET.2025.3645209"),
    "kani": ("Kamala Kani I, Pratap Singh", "Secure federated learning for detection and classification of attacks "
             "in multi-controller SDN network slices", "Engineering Research Express", 2026,
             "10.1088/2631-8695/ae654e"),
    "zainudin": ("Zainudin, Akter, Kim et al.", "Federated learning inspired low-complexity intrusion detection and "
                 "classification technique for SDN-based industrial CPS", "IEEE Transactions on Network and Service "
                 "Management", 2023, "10.1109/TNSM.2023.3299606"),
    "hu": ("Hu, Chen, Hu et al.", "Efficient and privacy-preserving network intrusion detection based on federated "
           "learning in SDN-enabled IIoT network", "IEEE Internet of Things Journal", 2025,
           "10.1109/JIOT.2025.3591598"),
    "kazmi": ("Kazmi, Qamar, Hassan et al.", "Threat intelligence with non-IID data in federated learning enabled "
              "intrusion detection for SDN: an experimental study", "ACIT", 2023, "10.1109/ACIT58888.2023.10453867"),
    "wang": ("Wang, Wang, Sun et al.", "SDN traffic anomaly detection method based on convolutional autoencoder and "
             "federated learning", "IEEE GLOBECOM", 2022, "10.1109/GLOBECOM48099.2022.10001438"),
    "fan": ("Fan, Lan, Zhou, Pan", "DDoS attack detection in SDN-assisted federated learning environment based on "
            "contrastive learning", "IEEE Access", 2025, "10.1109/ACCESS.2025.3582445"),
    "flip4": ("Zang, Zheng, Koziak, Zilberman", "Federated learning-based in-network traffic analysis on IoT edge",
              "IFIP Networking", 2023, "10.23919/IFIPNetworking57963.2023.10186438"),
    "mohammadifar": ("Mohammadifar, Javidan, Akbari", "Efficient DDoS detection in advanced mobile networks using "
                     "P4 programmability and federated learning", "Cluster Computing", 2025,
                     "10.1007/s10586-025-05332-x"),
    "flad": ("Doriguzzi-Corin, Siracusa", "FLAD: adaptive federated learning for DDoS attack detection",
             "Computers & Security", 2024, "10.1016/j.cose.2023.103597"),
    "anomalyflow": ("Melo, Bertoli, Nogueira, Santos", "Anomaly-Flow: a multi-domain federated generative "
                    "adversarial network for distributed denial-of-service detection", "IEEE Network", 2026,
                    "10.1109/MNET.2025.3567251"),
    "fleam": ("Li, Lyu, Liu, Zhang", "FLEAM: a federated learning empowered architecture to mitigate DDoS in "
              "industrial IoT", "IEEE Transactions on Industrial Informatics", 2022, "10.1109/TII.2021.3088938"),
    "neto": ("Neto, Dadkhah, Ghorbani", "Collaborative DDoS detection in distributed multi-tenant IoT using federated "
             "learning", "PST", 2022, "10.1109/PST55820.2022.9851984"),
    "gulomov": ("Gulomov, Jumayev, Bozorov et al.", "Integrated anomaly detection and mitigation in SDN "
                "environments: a hybrid approach", "Computers", 2026, "10.3390/computers15090641"),
    "fl4sdn": ("Tran, Tran", "FL4SDN: a fast-convergent federated learning for distributed and heterogeneous SDN",
               "IEEE Intelligent Systems", 2025, "10.1109/MIS.2024.3453308"),
    "cfl": ("Chetouane, Karoui", "New continual federated learning system for intrusion detection in SDN-based edge "
            "computing", "Concurrency and Computation: Practice and Experience", 2024, "10.1002/cpe.8332"),
    "flndr": ("Pillai, Mathivanan", "FL-NDR: a federated unlearning-driven network detection and response system "
              "for DDoS defence in software-defined networks", "International Journal of Safety and Security "
              "Engineering", 2026, "10.18280/ijsse.160615"),
    "ma": ("Ma, Su", "Collaborative DDoS defense for SDN-based AIoT with autoencoder-enhanced federated learning",
           "Information Fusion", 2025, "10.1016/j.inffus.2024.102820"),
    "ranpara": ("Ranpara, Patel, Kumar et al.", "Scalable architecture for autonomous malware detection and defense "
                "in software-defined networks using federated learning approaches", "Scientific Reports", 2025,
                "10.1038/s41598-025-14512-z"),
    "meta": ("Kartadie, Marpanaji, Maman Abadi", "Federated learning for low-rate DDoS detection in multi-controller "
             "software defined networks: a meta analysis", "Journal of Telecommunications and Information "
             "Technology", 2026, "10.26636/jtit.2026.2.2552"),
    "batool": ("Batool, Aslam, Akpokodje et al.", "A comprehensive review of DDoS detection and mitigation in SDN "
               "environments: machine learning, deep learning, and federated learning perspectives", "Electronics",
               2025, "10.3390/electronics14214222"),
    "chet_rev": ("Chetouane, Karoui", "A systematic review of federated learning based intrusion detection systems "
                 "in software defined networking", "Telecommunication Systems", 2026, "10.1007/s11235-026-01532-x"),
    "tang": ("Tang, Dai, Yan, Li", "When SDN meets low-rate threats: a survey of attacks and countermeasures in "
             "programmable networks", "ACM Computing Surveys", 2024, "10.1145/3704434"),
    # further papers, listed only
    "fldfa": ("Kumari, Thakkar, Solanki et al.", "FL-DFA: federated learning-based defense framework against DDoS "
              "attacks in SDN environment using beyond 5G network", "IEEE Globecom Workshops", 2025,
              "10.1109/GCWkshps68340.2025.11590979"),
    "limefedavg": ("Qamar, Kazmi, Rashid et al.", "LIME-FedAvg: enhancing federated learning for intrusion detection "
                   "in SDN with explainable AI", "IEEE IICAIET", 2026, "10.1109/IICAIET70567.2026.11805524"),
    "kazmi2": ("Kazmi, Hassan, Qamar et al.", "An enhanced federated learning framework for intrusion detection in "
               "SDN using local interpretable model-agnostic explanations", "ICEEI", 2025,
               "10.1109/ICEEI68459.2025.11331224"),
    "zeroday": ("M, S, S.A", "An explainable federated learning-based intrusion detection framework for zero-day "
                "cybersecurity threats in SDN", "IC-ICNS", 2026, "10.1109/IC-ICNS68863.2026.11537696"),
    "feddos": ("Zainudin, Akter, Kim et al.", "FedDDoS: an efficient federated learning-based DDoS attacks "
               "classification in SDN-enabled IIoT networks", "ICTC", 2022, "10.1109/ICTC55196.2022.9952610"),
    "duy": ("Duy, Hung, Ha et al.", "Federated learning-based intrusion detection in SDN-enabled IIoT networks",
            "NICS", 2021, "10.1109/NICS54270.2021.9701525"),
    "hfl": ("Baghalzadeh, Derakhshanfard, Kargar et al.", "A resource-aware framework for energy and bandwidth "
            "efficient IoT intrusion detection using lightweight federated learning over SDN", "Scientific Reports",
            2026, "10.1038/s41598-026-74166-3"),
    "aero": ("Ali, Hu, Li et al.", "Federated learning augmented cybersecurity for SDN-based aeronautical "
             "communication network", "Electronics", 2025, "10.3390/electronics14081535"),
    "frl5g": ("Shameli, Rajkumar", "Design of an AI-driven secure 5G-SDN framework with federated reinforcement "
              "learning for anomaly detection, mitigation, and attack forensics", "Frontiers in Artificial "
              "Intelligence", 2026, "10.3389/frai.2026.1701944"),
    "drones": ("Sumadi, Alsubhi", "DDoS attack detection using semi-supervised hyperparameter optimized federated "
               "learning in software defined internet of drones", "International Journal of Machine Learning and "
               "Cybernetics", 2026, "10.1007/s13042-026-03108-2"),
    "ota": ("Srikanth, Karri", "Secure federated multi-vector DDoS detection with explainable SDN-IoT framework: "
            "fortified OTA updates", "Journal of Cloud Computing", 2026, "10.1186/s13677-026-00994-3"),
    "jyoth": ("Jyothsna et al.", "Design of an improved model for DDoS mitigation in SDN-IoT using TGNN, QAOA, and the "
              "federated adversarial learning process", "Engineering, Technology & Applied Science Research", 2025,
              "10.48084/etasr.12295"),
}
ORDER = list(REFS)
NUM = {k: i + 1 for i, k in enumerate(ORDER)}


def c(*keys):
    return "[" + ", ".join(str(NUM[k]) for k in keys) + "]"


def table(rows, widths, cap):
    t = Table([[Paragraph(fix(x), S["cell"]) for x in r] for r in rows], colWidths=[w * mm for w in widths],
              repeatRows=1)
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.8, colors.black),
                           ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                           ("LINEBELOW", (0, -1), (-1, -1), 0.8, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6)]))
    return [P(cap, "cap"), t, Spacer(1, 6)]


HEAD = ["Ref.", "Paper", "Federated method and model", "Data: dataset or SDN testbed", "Attacks; response"]
W = [10, 34, 40, 44, 38]


def rows(entries):
    return [HEAD] + [[c(k)] + list(r) for k, *r in entries]


st = [P("Federated Learning for Attack Detection in SDN: Related Papers", "title"),
      P("Search of 6 December 2026: web search and Crossref queries; every DOI checked on Crossref", "sub")]

st += [P("1. How the search was done", "h"),
       P("We searched the web and Crossref for papers that combine federated learning with software-defined "
         "networking, OpenFlow, SDN controllers or programmable switches, and kept those about attack or anomaly "
         "detection. Twelve Crossref queries (for example \"federated learning multi-controller SDN\", \"federated "
         "learning OpenFlow\", \"federated learning low-rate DDoS SDN\", \"federated XGBoost intrusion detection\") "
         "returned about 70 papers with \"federated\" and an SDN term in the title; papers in which SDN serves "
         "federated learning (client selection, routing of model updates, handover) were set aside. Each paper "
         "below is described from its abstract only. Details such as the aggregation rule or the switch "
         "statistics used must be checked in the full text before a paper is cited for them.")]

st += [P("2. What the papers have in common", "h"),
       L("<b>Mostly recent.</b> All but one of the papers below appeared in 2022 or later; most in 2024-2026."),
       L("<b>Averaging of neural networks.</b> Almost all train a DNN, CNN, LSTM, GRU or a hybrid and combine the "
         "controllers' models with FedAvg or a weighted average " + c("rohith", "mateus", "amrani", "zhou", "ali",
                                                                      "fl4sdn") + ". Tree models are rare: FLIP4 "
         "trains federated tree models for a P4 switch " + c("flip4") + "; one paper combines XGBoost and "
         "LightGBM with FL " + c("amin") + "; one uses XGBoost only to select features " + c("yao") + ". We found "
         "no paper that trains histogram-based (lossless) federated XGBoost across SDN controllers."),
       L("<b>Offline datasets, not switch counters.</b> Most evaluate on InSDN, CICDDoS2019, CICIDS2017, "
         "NSL-KDD, UNSW-NB15 or Edge-IIoTset " + c("fotse", "rohith", "amin", "zainudin", "zhou", "houda") +
         ", whose features are computed from packet captures. Few generate their data on an SDN emulation "
         "(Mininet with Ryu or Floodlight and Open vSwitch) " + c("yao", "fan", "fedadapt", "yeboah", "gulomov") +
         " or test online on an SDN testbed " + c("fotse", "shamim1") + "."),
       L("<b>High-rate attacks.</b> The attacks are DDoS floods (SYN, UDP, DNS) and the attack classes of the "
         "datasets. Low-rate DDoS appears in one paper (CAIDA data) " + c("ali") + " and in a meta-analysis " +
         c("meta") + ". <b>We found no paper that applies federated learning to flow table overflow or LOFT "
         "attacks.</b> The LOFT defenses surveyed by Tang et al. " + c("tang") + " each run on one controller."),
       L("<b>Detection more than response.</b> Most stop at detection. Mitigation appears in MiTFed " +
         c("houda") + ", XDP firewalls " + c("dimolianis") + ", OpenFlow and P4 policy enforcement " +
         c("gulomov", "flndr") + " and fog-based mitigation " + c("fleam") + "."),
       L("<b>Different attacks at different participants</b> is the setting of a few papers: domains holding "
         "different DDoS sub-attacks " + c("yin") + ", members with new attack profiles " + c("flad") +
         ", a client that starts federated training when it detects a new intrusion " + c("cfl") + ", and "
         "non-IID studies on InSDN " + c("kazmi", "limefedavg") + ". The meta-analysis of 39 papers states that "
         "no benchmark models multi-controller topology, low-rate attacks and different traffic at different "
         "controllers together " + c("meta") + "."),
       L("<b>Securing the federation:</b> homomorphic encryption " + c("shamim1", "shamim2", "zhou") +
         ", blockchain reputation against poisoning " + c("yin", "houda") + ", Byzantine-robust client selection " +
         c("kani") + ", and federated unlearning of a compromised controller's contribution " +
         c("ulnet", "flndr") + "."),
       L("<b>One honest warning in the literature:</b> a federated malware detector reached 96 % on balanced data "
         "but 59.5 % on imbalanced real-world data " + c("ranpara") + ".")]

st += [P("3. Papers closest to FEVER", "h"),
       *table(rows([
           ("fotse", "Fotse et al., FedLAD, IEEE Trans. Computers 2025", "FL across the controllers of a "
            "multi-controller SDN", "InSDN, CICDDoS2019, CICDoS2017; also real-time traffic in an SDN",
            "application- and transport-layer DDoS; detection"),
           ("alkhamisi", "Alkhamisi et al., FedSec, Algorithms 2024", "FL run only on nodes chosen by importance; "
            "flow table updated from the global model", "not stated in the abstract", "attacks on the data plane "
            "of a multi-controller SDN; detection and classification"),
           ("ali", "Ali et al., Applied Sciences 2023", "weighted FL in the SDN control plane", "CAIDA",
            "low-rate DDoS in IoT; detection"),
           ("houda", "Houda et al., MiTFed, IEEE TNSE 2023", "FL among SDN domains, with blockchain",
            "NSL-KDD", "DDoS and intrusions; collaborative mitigation"),
           ("yin", "Yin et al., Sensors 2022", "FL among domains; blockchain reputation of participants",
            "dataset split into DDoS sub-attacks per domain", "five DDoS types; detection; data poisoning"),
           ("dimolianis", "Dimolianis et al., CloudNet 2022", "FL with a trusted aggregator", "production "
            "traffic traces", "DDoS; XDP firewalls"),
           ("yao", "Yao and Guinko, ICIN 2026", "each Ryu controller a client; parameters sent to a central "
            "aggregator; XGBoost feature selection, DNN", "private dataset from Mininet and Ryu; 5 clients", "DDoS; detection"),
           ("zhou", "Zhou et al., Computer Journal 2025", "FL among SDN controllers; 1DCNN-Transformer-BiLSTM; "
            "multi-key homomorphic encryption", "CICDDoS2019", "DDoS; detection"),
           ("rohith", "Rohith et al., LightIDS-SDN, Sci. Rep. 2026", "FedAvg across SDN controllers; "
            "Transformer, capsule and BiLSTM model", "InSDN", "intrusions; detection with SHAP"),
           ("mateus", "Mateus et al., ICNC 2024", "FL; DNN, CNN, LSTM", "not stated in the abstract",
            "UDP, TCP SYN and DNS floods; detection"),
           ("amrani", "Amrani et al., WINCOM 2025", "FL; DNN, CNN, LSTM", "not stated in the abstract",
            "UDP and TCP SYN floods; detection"),
           ("amin", "Amin et al., Sci. Rep. 2025", "FL with XGBoost and LightGBM", "NSL-KDD, CICIDS2017",
            "intrusions; detection and response"),
           ("fedadapt", "Mateus et al., FedAdapt++, SMARTCOMP 2026", "middleboxes in the data plane as FL "
            "clients; local differential privacy", "Mininet, Ryu, Flower; Edge-IIoTset, CIC-IDS2019",
            "intrusions; detection"),
           ("yeboah", "Yeboah et al., Smart Mobility 2026", "SDN controllers of IoT domains as FL clients",
            "Docker and Mininet testbed", "IoT intrusions; detection"),
           ("shamim1", "Shamim et al., Sensors 2026", "GRU; threshold homomorphic encryption; SHAP", "online "
            "inference on a real-time SDN testbed", "control-plane attacks; detection"),
           ("gulomov", "Gulomov et al., Computers 2026", "all modules trained with FL", "Mininet, Ryu, 10 Open "
            "vSwitch switches; CICIDS2017", "anomalies; enforcement through OpenFlow and P4"),
           ("ulnet", "Tran, ULNet, IEEE Netw. Letters 2026", "FL among SDN controllers on coresets; federated "
            "unlearning", "SDN control-plane datasets", "control-plane anomalies; removes a poisoned "
            "controller's contribution"),
           ("kani", "Kamala Kani and Singh, Eng. Res. Express 2026", "FL with weighted client selection against "
            "Byzantine clients; ANN", "not stated in the abstract", "attacks on multi-controller SDN network "
            "slices; detection"),
       ]), W, "Table 1. Federated learning across SDN controllers or domains for attack detection."),
       ]

st += [P("4. Related federated designs (edge, programmable switches, method papers)", "h"),
       *table(rows([
           ("flip4", "Zang et al., FLIP4, IFIP Networking 2023", "federated tree models; inference in the P4 data "
            "plane of the edge gateway", "IoT traffic; bmv2 software switch", "IoT attacks; in-network "
            "labelling"),
           ("mohammadifar", "Mohammadifar et al., Cluster Computing 2025", "FL with features from P4 metadata; "
            "MLP, CNN", "CIC-DDoS2019", "DDoS in mobile networks; detection"),
           ("flad", "Doriguzzi-Corin and Siracusa, FLAD, Computers & Security 2024", "adaptive FL: more work for "
            "members whose attacks are harder to learn, no shared test data", "recent DDoS dataset", "DDoS; "
            "detection (not SDN-specific)"),
           ("anomalyflow", "Melo et al., Anomaly-Flow, IEEE Network 2026", "FL with GANs that generate synthetic "
            "flows", "three network datasets", "DDoS across domains; F1 0.747"),
           ("fleam", "Li et al., FLEAM, IEEE TII 2022", "FL with fog/edge computing", "IIoT", "DDoS; "
            "collaborative mitigation"),
           ("neto", "Neto et al., PST 2022", "FL among tenants' edge nodes", "multi-tenant IoT", "DDoS; "
            "detection and classification"),
           ("zainudin", "Zainudin et al., IEEE TNSM 2023", "low-complexity FL model; Chi-square and correlation "
            "feature selection", "InSDN, Edge-IIoTset", "intrusions in SDN-based industrial CPS"),
           ("hu", "Hu et al., SFLNID, IEEE IoT Journal 2025", "FL with focal loss, Wasserstein regularisation, "
            "adaptive differential privacy; CNN-GRU", "ToN-IoT, RT-IoT, Edge-IIoT", "intrusions in SDN-enabled "
            "IIoT"),
           ("wang", "Wang et al., GLOBECOM 2022", "FL with a convolutional autoencoder", "encrypted traffic at "
            "SDN edge devices", "anomalies; detection"),
           ("kazmi", "Kazmi et al., ACIT 2023", "FL under non-IID data", "InSDN", "feature importance varies "
            "strongly between non-IID clients"),
           ("cfl", "Chetouane and Karoui, CPE 2024", "continual FL: a client starts training when it detects a "
            "new intrusion and chooses whether to deploy the new model", "SDN-based edge cloud", "intrusions"),
           ("fl4sdn", "Tran and Tran, FL4SDN, IEEE Intelligent Systems 2025", "weighted averaging by agreement of "
            "local and global gradients; convergence proof", "several topologies", "fewer communication rounds "
            "than FedAvg"),
           ("fan", "Fan et al., IEEE Access 2025", "detector for DDoS against an SDN that carries FL traffic",
            "Mininet dataset", "DDoS; detection"),
           ("flndr", "Pillai and Mathivanan, FL-NDR, IJSSE 2026", "FL with federated unlearning", "SDN DDoS "
            "dataset", "DDoS; OpenFlow rules as response"),
           ("ma", "Ma and Su, Information Fusion 2025", "autoencoder-enhanced FL", "SDN-based AIoT", "DDoS; "
            "collaborative defense"),
           ("ranpara", "Ranpara et al., Sci. Rep. 2025", "FL in an SDN defense architecture", "CICIDS2017, "
            "UNSW-NB15", "DDoS, botnet, exfiltration; 96 % balanced, 59.5 % imbalanced"),
       ]), W, "Table 2. Related federated designs.")]

st += [P("5. Surveys", "h"),
       L(c("meta") + " Kartadie et al. (2026): meta-analysis of 39 papers (2020-2026) on FL for low-rate DDoS in "
         "multi-controller SDN; pooled precision 98.25 %; federated and central accuracy differ by 0.27 points; "
         "no benchmark with multi-controller topology, low-rate attacks and different traffic per controller."),
       L(c("batool") + " Batool et al. (2025): review of ML, DL and FL for DDoS in SDN."),
       L(c("chet_rev") + " Chetouane and Karoui (2026): systematic review of FL-based IDS in SDN."),
       L(c("tang") + " Tang et al. (2024): survey of low-rate threats, including LOFT, in programmable networks "
         "(not about FL).")]

st += [P("6. Further papers found (same pattern: FL of neural networks on public datasets)", "h"),
       P("FL-DFA " + c("fldfa") + "; LIME-FedAvg and a LIME-based model selection " + c("limefedavg", "kazmi2") +
         "; zero-day detection with held-out classes " + c("zeroday") + "; FedDDoS " + c("feddos") +
         "; FL in SDN-enabled IIoT " + c("duy") + "; hierarchical FL with SDN enforcement " + c("hfl") +
         "; SDN aeronautical networks " + c("aero") + "; federated reinforcement learning in 5G-SDN " +
         c("frl5g") + "; software-defined internet of drones " + c("drones") + "; SDN-IoT with OTA updates " +
         c("ota") + "; federated adversarial learning " + c("jyoth") + ". About ten more papers with \"federated\" "
         "and \"SDN\" in the title appeared only in journals outside networking and security, or under an "
         "expression of concern; they were not reviewed.")]

st += [P("7. Where FEVER stands against this literature", "h"),
       Paragraph("<b>Say:</b> " + fix(
           "Federated learning across SDN controllers is an active topic, but the papers average neural networks, "
           "evaluate mostly on public datasets built from packet captures, target high-rate DDoS, and mostly stop "
           "at detection. We found none on LOFT. FEVER differs in four ways: lossless histogram federated XGBoost "
           "instead of averaging, only the counters an OpenFlow switch reports, a testbed with real Open vSwitch "
           "switches and Ryu controllers, and eviction plus blocking as the response."), S["say"]),
       L("<b>Closest ideas to cite:</b> FedLAD " + c("fotse") + " and FedSec " + c("alkhamisi") + " (FL across "
         "SDN controllers), Yin et al. " + c("yin") + " (different attacks per domain, poisoning), FLAD " +
         c("flad") + " and continual FL " + c("cfl") + " (new attacks at one member, related to our time to "
         "protection), ULNet " + c("ulnet") + " (a poisoned controller), FLIP4 " + c("flip4") + " (federated "
         "trees), and the meta-analysis " + c("meta") + " (no benchmark with different traffic per controller)."),
       L("<b>Claim with care:</b> write \"we found no paper\" on federated learning against LOFT, not \"no paper "
         "exists\"; this search covers titles and abstracts, not full texts.")]

st += [P("References", "h")]
for k in ORDER:
    a, t, v, y, d = REFS[k]
    st.append(Paragraph(fix(f"[{NUM[k]}] {a}, \"{t},\" <i>{v}</i>, {y}. doi:{d}"), S["ref"]))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm,
                        bottomMargin=18 * mm, title="Federated Learning for Attack Detection in SDN: Related Papers",
                        author="")
doc.build(st)
print(OUT)
