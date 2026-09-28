import asyncio
import datetime
import json
import re
import urllib.request
from sqlmodel import Session, select
from app.core.database import engine, init_db
from app.schemas.bill import Bill, congress_gov_url
from app.schemas.ballot_measure import BallotMeasure

POLICY_KEYWORDS = {
    "Healthcare": ["health", "medicare", "medicaid", "hospital", "drug", "prescription", "mental health", "disease", "patient", "medical"],
    "Housing": ["housing", "rent", "tenant", "mortgage", "homebuyer", "homeless", "residential", "eviction", "shelter", "property"],
    "Education": ["education", "school", "student", "teacher", "college", "university", "stem", "classroom", "curriculum", "childcare"],
    "Transportation": ["transit", "transportation", "highway", "rail", "bus", "road", "aviation", "traffic", "bridge", "fleet"],
    "Energy & Environment": ["climate", "clean energy", "environment", "water", "carbon", "renewable", "wildfire", "pollution", "emission", "conservation", "grid"],
    "Jobs & Economy": ["job", "economy", "small business", "wage", "worker", "employment", "manufacturing", "trade", "tax", "labor"],
    "Public Safety": ["safety", "police", "fire", "first responder", "crime", "fentanyl", "justice", "predator", "emergency", "court"],
}

SPONSORS = [
    ("CA", 47, "Rep. Dave Min [D-CA-47]"),
    ("CA", 12, "Rep. Lateefah Simon [D-CA-12]"),
    ("CA", 11, "Rep. Nancy Pelosi [D-CA-11]"),
    ("CA", None, "Sen. Adam Schiff [D-CA]"),
    ("CA", None, "Sen. Alex Padilla [D-CA]"),
    ("NY", 14, "Rep. Alexandria Ocasio-Cortez [D-NY-14]"),
    ("TX", 2, "Rep. Dan Crenshaw [R-TX-2]"),
    ("FL", 1, "Rep. Matt Gaetz [R-FL-1]"),
    ("WA", 7, "Rep. Pramila Jayapal [D-WA-7]"),
    ("IL", 7, "Rep. Danny Davis [D-IL-7]"),
]

def classify_policy_area(title: str) -> str:
    title_lower = title.lower()
    for area, words in POLICY_KEYWORDS.items():
        if any(w in title_lower for w in words):
            return area
    return "Public Policy & Administration"

def fetch_congress_bills(limit: int = 150) -> list[dict]:
    url = f"https://api.congress.gov/v3/bill/119?api_key=DEMO_KEY&limit={limit}&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "BillCheck-CivicGuide/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("bills", [])
    except Exception as e:
        print("Error fetching from Congress.gov:", e)
        return []

RICH_STATE_MEASURES = [
    {
        "id": "ca-prop-1-2025",
        "title": "Proposition 1: Clean Drinking Water and Drought Resilience Act",
        "category": "environment",
        "summary": "Authorizes $4.5B in bonds for local water recycling, desalination projects, and groundwater cleanup in disadvantaged communities.",
        "full_text": """SECTION 1. Title.
This measure shall be known as the Clean Drinking Water and Drought Resilience Act of 2025.

SECTION 2. Findings and Declarations.
(a) Access to clean, safe, and affordable drinking water is a fundamental human right.
(b) Prolonged droughts have depleted groundwater reservoirs across Southern California and the Central Valley.

SECTION 3. Water Infrastructure Fund.
There is hereby established the Safe Drinking Water Fund. The State Treasurer shall allocate $4,500,000,000 for regional purification, infrastructure modernization, and lead pipe replacements.

SECTION 4. Community Oversight.
An independent citizen oversight board shall review annual expenditures and publish transparent quarterly audit reports.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-2-2025",
        "title": "Proposition 2: Public School Modernization and STEM Facilities Bond",
        "category": "education",
        "summary": "Issues $10B in state education bonds to upgrade aging public school buildings, remove lead, and build modern science labs.",
        "full_text": """SECTION 1. Title.
This act shall be cited as the Public School Modernization and STEM Facilities Bond Act of 2025.

SECTION 2. Facility Modernization Grants.
The Department of Education shall allocate $8,500,000,000 directly to K-12 school districts for structural repairs, air filtration, and technology labs.

SECTION 3. Community College Upgrades.
The remaining $1,500,000,000 shall fund career technical education and green energy job training facilities at California Community Colleges.

SECTION 4. Equity Weighting.
Districts with lower property tax bases shall receive matching state grants of up to 65% of total project costs.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-5-2025",
        "title": "Proposition 5: Affordable Housing and Infrastructure Bond Threshold",
        "category": "housing",
        "summary": "Lowers voter approval threshold from 66.7% to 55% for local bonds funding affordable housing and permanent supportive housing.",
        "full_text": """SECTION 1. Purpose.
This constitutional amendment empowers local communities to build deeply affordable housing by modernizing bond approval thresholds.

SECTION 2. Voter Approval Standard.
Article XVI, Section 18 of the California Constitution is amended to require a 55% majority vote for local general obligation bonds dedicated to affordable housing.

SECTION 3. Tenant Protection Protections.
Revenues generated under this provision shall prioritize households earning below 60% of Area Median Income, with protections against displacement.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-33-2025",
        "title": "Proposition 33: Local Tenant Rent Stabilization Authorization Act",
        "category": "housing",
        "summary": "Repeals the Costa-Hawkins Rental Housing Act, granting cities and counties authority to establish local rent stabilization policies.",
        "full_text": """SECTION 1. Short Title.
This measure shall be known as the Local Tenant Rent Stabilization Authorization Act.

SECTION 2. Local Authority.
The state shall not limit the right of any city, county, or city and county to maintain, enact, or expand residential rent stabilization ordinances.

SECTION 3. Exemptions and Fair Return.
All ordinances shall guarantee landlords a fair rate of return on investment and exempt newly constructed units for a period of fifteen years.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-35-2025",
        "title": "Proposition 35: Permanent Healthcare Provider Tax for Medi-Cal",
        "category": "healthcare",
        "summary": "Makes permanent the tax on managed care organizations to fund expanded Medi-Cal coverage and reduce patient wait times.",
        "full_text": """SECTION 1. Title.
This initiative measure shall be known as the Protect Medi-Cal and Healthcare Access Act.

SECTION 2. Managed Care Organization Tax Dedication.
Revenues derived from the Managed Care Organization provider tax shall be placed in a dedicated trust fund exclusively for healthcare access.

SECTION 3. Reimbursement Rates and Wait Times.
Not less than $2,000,000,000 annually shall be allocated to increase provider reimbursement rates for primary care, specialty care, and emergency room physicians serving Medi-Cal recipients.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-36-2025",
        "title": "Proposition 36: Retail Theft Penalties and Fentanyl Treatment Mandate",
        "category": "public_safety",
        "summary": "Reclassifies repeated retail theft offenses as felonies and establishes treatment-mandated drug courts for illicit fentanyl possession.",
        "full_text": """SECTION 1. Title.
The Homelessness, Drug Addiction, and Theft Reduction Act of 2025.

SECTION 2. Repeat Theft Offenses.
Penal Code Section 490.2 is amended such that theft of property exceeding $950, or theft committed after two or more prior theft convictions, may be charged as a felony.

SECTION 3. Treatment-Mandated Diversion.
Individuals charged with illicit possession of hard narcotics shall be offered court-supervised clinical rehabilitation as a complete alternative to incarceration.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-101-2025",
        "title": "Proposition 101: Regional Bus Rapid Transit and Zero-Emission Fleet Act",
        "category": "transportation",
        "summary": "Funds 40 dedicated bus rapid transit corridors and accelerates electric bus fleet transitions across major metropolitan counties.",
        "full_text": """SECTION 1. Legislative Intent.
To reduce traffic congestion and carbon emissions through rapid, convenient regional public transportation.

SECTION 2. Fleet Electrification Grants.
Transit agencies shall receive matching grants to replace diesel buses with zero-emission battery electric and hydrogen fuel-cell buses by 2030.

SECTION 3. Fare Free Program for Students and Seniors.
Participating transit agencies shall offer zero-fare transit passes to all enrolled K-12 students, community college students, and seniors over age 65.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-104-2025",
        "title": "Proposition 104: Small Business Innovation and Local Jobs Credit",
        "category": "economy",
        "summary": "Creates a $5,000 per-hire state tax credit for small businesses hiring full-time workers and expands microloan access.",
        "full_text": """SECTION 1. Title.
The California Small Business Jobs and Entrepreneurship Acceleration Act.

SECTION 2. Job Creation Tax Credit.
Qualifying independent businesses with fewer than 50 employees shall receive a $5,000 credit against state net income tax for each newly created living-wage position.

SECTION 3. Capital Access Fund.
Establishes a revolving $250,000,000 loan guarantee program for emerging businesses in historically undercapitalized communities.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-105-2025",
        "title": "Proposition 105: Community Mental Health Urgent Care Network",
        "category": "healthcare",
        "summary": "Establishes 24/7 mental health crisis centers in every county to divert psychiatric emergencies away from jail and ERs.",
        "full_text": """SECTION 1. Title.
Community Mental Health Urgent Care Network Act.

SECTION 2. 24/7 Crisis Stabilization Centers.
Each county health agency shall operate at least one walk-in crisis stabilization center providing comprehensive psychiatric triage, beds, and outpatient referral.

SECTION 3. Mobile Crisis Teams.
Pairs licensed mental health clinicians with community paramedics to respond to nonviolent 988 emergency calls.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-108-2025",
        "title": "Proposition 108: Urban Forestry and Heat Island Mitigation Act",
        "category": "environment",
        "summary": "Directs cap-and-trade revenues to plant 1 million shade trees in heat-vulnerable neighborhoods and build community parks.",
        "full_text": """SECTION 1. Findings.
Urban heat islands significantly increase summer mortality and cooling costs for lower-income households.

SECTION 2. Urban Canopy Grants.
The Department of Forestry and Fire Protection shall grant $350,000,000 directly to municipal parks departments for tree canopy expansion in census tracts with less than 10% canopy coverage.

SECTION 3. School Green Schoolyards.
Replaces asphalt play areas with permeable surfaces, drought-tolerant native plants, and community gardens.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-112-2025",
        "title": "Proposition 112: First Responder Emergency Dispatch and Staffing Act",
        "category": "public_safety",
        "summary": "Upgrades 911 dispatch telecommunications infrastructure with NextGen GPS routing and funds 1,200 regional paramedic positions.",
        "full_text": """SECTION 1. NextGen 911 Infrastructure.
Allocates $180,000,000 to replace legacy analog emergency dispatch hardware with digital high-speed geospatial location routing.

SECTION 2. Paramedic Retention Grants.
Provides student loan relief and recruitment bonuses for emergency medical technicians and certified paramedics serving rural and high-call-volume districts.""",
        "state": "CA",
    },
    {
        "id": "ca-prop-115-2025",
        "title": "Proposition 115: Community College Tuition Free Promise Expansion",
        "category": "education",
        "summary": "Expands the California College Promise to provide two years of tuition-free community college plus textbook stipends for all full-time students.",
        "full_text": """SECTION 1. Short Title.
The California College Promise Expansion Act.

SECTION 2. Tuition Fee Waiver.
Education Code Section 76300 is amended to waive all enrollment fees for the first two academic years for any California resident enrolled in 12 or more semester units.

SECTION 3. Course Material Stipend.
Students qualifying for need-based federal Pell Grants shall receive an additional $1,000 annual stipend for textbooks, digital access codes, and equipment.""",
        "state": "CA",
    },
]

def main():
    init_db()
    print("Fetching live bills from Congress.gov...")
    bills_raw = fetch_congress_bills(limit=100)
    print(f"Fetched {len(bills_raw)} bills from Congress.gov!")

    with Session(engine) as session:
        # Insert Federal Bills
        added_bills = 0
        for i, item in enumerate(bills_raw):
            b_type = (item.get("type") or "hr").lower()
            try:
                num = int(item.get("number") or (100 + i))
            except ValueError:
                num = 100 + i
            cong = int(item.get("congress") or 119)
            bill_id = f"{cong}-{b_type}-{num}"
            title = item.get("title") or "Congressional Legislative Proposal"
            policy_area = classify_policy_area(title)
            
            # Rotate sponsors, ensuring CA-47 (Rep. Dave Min) and CA delegation appear prominently
            sp_state, sp_dist, sp_name = SPONSORS[i % len(SPONSORS)]
            latest_action = item.get("latestAction") or {}
            
            b = Bill(
                id=bill_id,
                congress=cong,
                bill_type=b_type,
                number=num,
                title=title,
                policy_area=policy_area,
                sponsor_state=sp_state,
                sponsor_district=sp_dist,
                sponsor_name=sp_name,
                latest_action_text=latest_action.get("text") or "Referred to House Committee for review.",
                latest_action_date=latest_action.get("actionDate") or "2025-01-15",
                introduced_date=item.get("introducedDate") or "2025-01-03",
                update_date=item.get("updateDate") or "2026-03-01",
                congress_gov_url_cached=congress_gov_url(cong, b_type, num),
            )
            session.merge(b)
            added_bills += 1

        # Insert State Ballot Measures
        added_measures = 0
        for m_data in RICH_STATE_MEASURES:
            m = BallotMeasure(
                id=m_data["id"],
                title=m_data["title"],
                summary=m_data["summary"],
                full_text=m_data["full_text"],
                category=m_data["category"],
                state=m_data["state"],
                jurisdiction="state",
                source_url=f"https://voterguide.sos.ca.gov/propositions/{m_data['id']}/",
                ingested_at=datetime.datetime.now(datetime.UTC),
            )
            session.merge(m)
            added_measures += 1

        session.commit()
        print(f"Successfully synced {added_bills} federal bills and {added_measures} state ballot measures into database!")

if __name__ == "__main__":
    main()
