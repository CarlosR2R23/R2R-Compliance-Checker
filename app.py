import re
import requests
import streamlit as st
from pypdf import PdfReader
import io

# ── Page config ────────────────────────────────────────────────
st.set_page_config(
    page_title="R2R Compliance Check",
    page_icon="🏠",
    layout="centered",
)

# ── Styling ────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=DM+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* Hide streamlit branding */
#MainMenu, footer, header {visibility: hidden;}

.block-container {
    padding-top: 2.5rem;
    padding-bottom: 3rem;
    max-width: 720px;
}

/* Hero */
.hero {
    background: #0A0A0A;
    border-radius: 16px;
    padding: 2.5rem 2rem;
    margin-bottom: 2rem;
    border: 1px solid #1e1e1e;
}
.hero h1 {
    color: #ffffff;
    font-size: 1.9rem;
    font-weight: 700;
    margin: 0 0 0.4rem 0;
    letter-spacing: -0.03em;
    line-height: 1.2;
}
.hero p {
    color: #888;
    font-size: 0.95rem;
    margin: 0;
    line-height: 1.6;
}
.hero .tag {
    display: inline-block;
    background: #1a1a1a;
    color: #4ade80;
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    padding: 3px 10px;
    border-radius: 20px;
    border: 1px solid #2a2a2a;
    margin-bottom: 1rem;
    letter-spacing: 0.05em;
}

/* Result cards */
.result-card {
    background: #f8f9fa;
    border-radius: 12px;
    padding: 1.5rem;
    margin-bottom: 1rem;
    border-left: 4px solid #0A0A0A;
}
.result-card.london {
    border-left-color: #f59e0b;
    background: #fffbeb;
}
.result-card.outside {
    border-left-color: #3b82f6;
    background: #eff6ff;
}
.result-card.warning {
    border-left-color: #ef4444;
    background: #fef2f2;
}
.result-card.lease {
    border-left-color: #8b5cf6;
    background: #f5f3ff;
}
.result-card.safe {
    border-left-color: #10b981;
    background: #ecfdf5;
}

.result-card h3 {
    font-size: 0.78rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #6b7280;
    margin: 0 0 0.5rem 0;
}
.result-card .verdict {
    font-size: 1.25rem;
    font-weight: 700;
    color: #0A0A0A;
    margin: 0 0 0.4rem 0;
}
.result-card .detail {
    font-size: 0.88rem;
    color: #4b5563;
    line-height: 1.6;
    margin: 0;
}

.guidance-item {
    background: white;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.6rem;
    border: 1px solid #e5e7eb;
    font-size: 0.88rem;
    color: #374151;
    line-height: 1.65;
}
.guidance-item strong {
    color: #0A0A0A;
}

.lease-match {
    background: white;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.6rem;
    border: 1px solid #ddd6fe;
}
.lease-match .found {
    font-family: 'DM Mono', monospace;
    font-size: 0.8rem;
    color: #7c3aed;
    font-weight: 500;
    margin-bottom: 0.3rem;
}
.lease-match .context {
    font-size: 0.85rem;
    color: #4b5563;
    line-height: 1.55;
}

.disclaimer {
    background: #f9fafb;
    border-radius: 8px;
    padding: 1rem 1.2rem;
    font-size: 0.8rem;
    color: #9ca3af;
    line-height: 1.6;
    border: 1px solid #f3f4f6;
    margin-top: 1.5rem;
}

.section-label {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #9ca3af;
    margin: 1.8rem 0 0.8rem 0;
}

.stButton > button {
    background: #0A0A0A !important;
    color: white !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.65rem 2rem !important;
    font-weight: 600 !important;
    font-size: 0.95rem !important;
    width: 100% !important;
    transition: opacity 0.2s !important;
}
.stButton > button:hover {
    opacity: 0.85 !important;
}
</style>
""", unsafe_allow_html=True)

# ── Data ───────────────────────────────────────────────────────
GREATER_LONDON_AUTHORITIES = {
    "barking and dagenham", "barnet", "bexley", "brent", "bromley",
    "camden", "city of london", "croydon", "ealing", "enfield",
    "greenwich", "hackney", "hammersmith and fulham", "haringey",
    "harrow", "havering", "hillingdon", "hounslow", "islington",
    "kensington and chelsea", "kingston upon thames", "lambeth",
    "lewisham", "merton", "newham", "redbridge",
    "richmond upon thames", "southwark", "sutton", "tower hamlets",
    "waltham forest", "wandsworth", "westminster",
}

ACTIVE_ENFORCEMENT = {"westminster", "camden", "tower hamlets"}

RISK_PATTERNS = {
    "Subletting restrictions": [
        r"shall not sublet", r"shall not assign", r"not to sublet",
        r"not to underlet", r"sub-?let", r"sub-?letting",
        r"underletting", r"assign(ing|ment)? (of )?(this|the) (lease|tenancy)",
    ],
    "Consent requirements": [
        r"without (the )?(prior )?(written )?consent",
        r"with the (prior )?(written )?consent of the landlord",
        r"landlord'?s (prior )?(written )?consent",
        r"permission of the landlord",
    ],
    "Short-let / holiday let restrictions": [
        r"airbnb", r"holiday let", r"short-?term let",
        r"short-?term occupation", r"serviced accommodation",
        r"licens(e|ee|ed) (to occupy|agreement)",
        r"\bguests?\b.{0,30}(stay|occupy|reside)",
    ],
    "Use restrictions": [
        r"single private dwelling", r"private residence only",
        r"residential purposes only",
        r"shall not use the property for any purpose other than",
        r"not to carry on .{0,30}(business|trade)",
    ],
    "HMO-related": [
        r"\bhmo\b", r"house in multiple occupation",
        r"multiple occupancy", r"sharing (the|of the) property",
    ],
}

# ── Logic ──────────────────────────────────────────────────────
def lookup_postcode(postcode):
    url = f"https://api.postcodes.io/postcodes/{postcode.strip().replace(' ', '')}"
    try:
        r = requests.get(url, timeout=10)
    except requests.exceptions.RequestException:
        raise ConnectionError("Could not reach the postcode lookup service. Check your connection.")
    if r.status_code == 404:
        raise ValueError(f"'{postcode}' wasn't recognised as a valid UK postcode.")
    if r.status_code != 200:
        raise ConnectionError(f"Postcode service returned an error (status {r.status_code}). Try again.")
    data = r.json()
    if data.get("status") != 200 or not data.get("result"):
        raise ValueError(f"'{postcode}' wasn't recognised as a valid UK postcode.")
    return data["result"]


def check_compliance(postcode):
    result = lookup_postcode(postcode)
    la = result.get("admin_district", "Unknown")
    la_lower = la.strip().lower()
    is_london = la_lower in GREATER_LONDON_AUTHORITIES
    is_active = la_lower in ACTIVE_ENFORCEMENT
    return {
        "postcode": result.get("postcode"),
        "local_authority": la,
        "region": result.get("region"),
        "in_greater_london": is_london,
        "active_enforcement": is_active,
    }


def extract_pdf_text(file_bytes):
    reader = PdfReader(io.BytesIO(file_bytes))
    text = ""
    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"
    return text


def scan_lease(text):
    results = {}
    for category, patterns in RISK_PATTERNS.items():
        matches = []
        for pattern in patterns:
            for m in re.finditer(pattern, text, re.IGNORECASE):
                start = max(0, m.start() - 80)
                end = min(len(text), m.end() + 80)
                snippet = re.sub(r"\s+", " ", text[start:end].replace("\n", " ").strip())
                matches.append({"match": m.group(), "context": snippet})
        if matches:
            # Deduplicate by context
            seen = set()
            unique = []
            for m in matches:
                if m["context"] not in seen:
                    seen.add(m["context"])
                    unique.append(m)
            results[category] = unique
    return results

# ── UI ─────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
    <div class="tag">R2R · Airbnb · Short-Let</div>
    <h1>Property Compliance Check</h1>
    <p>Enter a postcode to check planning restrictions and short-let rules. Optionally upload a tenancy agreement to scan for subletting clauses.</p>
</div>
""", unsafe_allow_html=True)

# ── Inputs ─────────────────────────────────────────────────────
postcode_input = st.text_input(
    "UK Postcode",
    placeholder="e.g. SW1A 1AA or M1 1AE",
    label_visibility="visible"
)

st.markdown('<div class="section-label">Lease / Tenancy Agreement (optional)</div>', unsafe_allow_html=True)
uploaded_file = st.file_uploader(
    "Upload PDF",
    type=["pdf"],
    label_visibility="collapsed",
    help="Upload the tenancy agreement for the property you're considering."
)

run = st.button("Run Compliance Check")

# ── Results ────────────────────────────────────────────────────
if run:
    if not postcode_input.strip():
        st.error("Please enter a postcode to continue.")
    else:
        with st.spinner("Checking postcode..."):
            try:
                data = check_compliance(postcode_input.strip())

                st.markdown('<div class="section-label">Planning & Short-Let Rules</div>', unsafe_allow_html=True)

                # Location card
                st.markdown(f"""
                <div class="result-card">
                    <h3>Location</h3>
                    <div class="verdict">{data['postcode']}</div>
                    <div class="detail">{data['local_authority']} · {data['region']}</div>
                </div>
                """, unsafe_allow_html=True)

                if data["in_greater_london"]:
                    card_class = "london"
                    verdict = "90-Day Rule Applies"
                    detail = "This property is in Greater London. Entire-property short-term lets are capped at 90 nights per calendar year without planning permission."
                else:
                    card_class = "outside"
                    verdict = "Material Change of Use Test"
                    detail = f"Outside London — no automatic night cap, but frequent short-letting may require planning permission. Contact {data['local_authority']} Council to confirm their position."

                st.markdown(f"""
                <div class="result-card {card_class}">
                    <h3>Short-Let Rule</h3>
                    <div class="verdict">{verdict}</div>
                    <div class="detail">{detail}</div>
                </div>
                """, unsafe_allow_html=True)

                if data["active_enforcement"]:
                    st.markdown(f"""
                    <div class="result-card warning">
                        <h3>⚠ Enforcement Risk</h3>
                        <div class="verdict">Actively Enforcing Borough</div>
                        <div class="detail">{data['local_authority']} is one of the more actively enforcing boroughs for the 90-day rule. Factor in higher enforcement risk.</div>
                    </div>
                    """, unsafe_allow_html=True)

                # Guidance items
                st.markdown('<div class="section-label">What This Means for R2R</div>', unsafe_allow_html=True)

                if data["in_greater_london"]:
                    guidance = [
                        ("90-night cap", "The limit runs Jan 1–Dec 31 and applies across <strong>all platforms combined</strong> (Airbnb, Booking.com, Vrbo etc.) — not per platform."),
                        ("Hosted stays", "If you (the operator) are present during the stay, the 90-day cap does <strong>not</strong> apply."),
                        ("Beyond 90 nights", "Operating beyond the cap without planning permission is a breach — fines and enforcement action can follow."),
                        ("National registration scheme", "A mandatory STR registration scheme has been enabled by the Levelling Up and Regeneration Act 2023 but secondary legislation was not yet in force as of mid-2026. Check gov.uk for current status."),
                    ]
                else:
                    guidance = [
                        ("No fixed night limit", "But regularity and scale of short-letting can constitute a 'material change of use,' requiring planning permission."),
                        ("Control Areas", f"Some areas (e.g. Edinburgh) have designated Control Areas with stricter rules. Check whether {data['local_authority']} has any equivalent designation."),
                        ("Contact the council", f"Ask {data['local_authority']} planning department directly about their position on short-term letting before committing to a deal."),
                        ("National registration scheme", "A mandatory STR registration scheme has been enabled by the Levelling Up and Regeneration Act 2023 but secondary legislation was not yet in force as of mid-2026. Check gov.uk for current status."),
                    ]

                for title, detail in guidance:
                    st.markdown(f"""
                    <div class="guidance-item">
                        <strong>{title}:</strong> {detail}
                    </div>
                    """, unsafe_allow_html=True)

            except (ValueError, ConnectionError) as e:
                st.error(str(e))

        # ── Lease scanner ──────────────────────────────────────
        if uploaded_file is not None:
            st.markdown('<div class="section-label">Lease Clause Scan</div>', unsafe_allow_html=True)

            with st.spinner("Scanning lease..."):
                try:
                    file_bytes = uploaded_file.read()
                    text = extract_pdf_text(file_bytes)

                    if not text.strip():
                        st.warning("No text could be extracted from this PDF. It may be a scanned image — this scanner needs a text-based (selectable) PDF.")
                    else:
                        results = scan_lease(text)

                        if not results:
                            st.markdown("""
                            <div class="result-card safe">
                                <h3>Lease Scan Result</h3>
                                <div class="verdict">No Flagged Clauses Found</div>
                                <div class="detail">No common subletting or short-let restriction phrases were detected. This does not guarantee the lease has no restrictions — it may use different wording. Always read the full document.</div>
                            </div>
                            """, unsafe_allow_html=True)
                        else:
                            st.markdown(f"""
                            <div class="result-card warning">
                                <h3>Lease Scan Result</h3>
                                <div class="verdict">{sum(len(v) for v in results.values())} Clause(s) Flagged</div>
                                <div class="detail">Potentially restrictive phrases were found across {len(results)} category/categories. Review each one carefully before proceeding.</div>
                            </div>
                            """, unsafe_allow_html=True)

                            for category, matches in results.items():
                                st.markdown(f'<div class="section-label">{category}</div>', unsafe_allow_html=True)
                                for m in matches:
                                    st.markdown(f"""
                                    <div class="lease-match">
                                        <div class="found">Found: "{m['match']}"</div>
                                        <div class="context">...{m['context']}...</div>
                                    </div>
                                    """, unsafe_allow_html=True)

                except Exception as e:
                    st.error(f"Could not read the PDF: {e}")

        st.markdown("""
        <div class="disclaimer">
            <strong>Disclaimer:</strong> This tool provides a starting-point compliance overview, not legal advice. Rules change frequently — always verify with the relevant council and consult a solicitor before committing to any R2R deal. Lease scanning is keyword-based and may miss restrictions phrased differently.
        </div>
        """, unsafe_allow_html=True)
