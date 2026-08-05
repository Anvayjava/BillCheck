from sqlmodel import SQLModel


class DistrictRead(SQLModel):
    zip_code: str
    state_fips: str
    state_abbr: str
    state_name: str
    congress_session: str
    district_number: str
    district_label: str
