"""Preset Lahore service areas with hand-written neighbours (approximates a 5-7 km radius, no geocoding).
Kept in step with the frontend mock data."""
from rivalbite.models import ServiceArea

SERVICE_AREAS: list[ServiceArea] = [
    ServiceArea(id="johar-town", name="Johar Town", neighbours=['faisal-town', 'wapda-town']),
    ServiceArea(id="faisal-town", name="Faisal Town", neighbours=['johar-town', 'model-town']),
    ServiceArea(id="wapda-town", name="Wapda Town", neighbours=['johar-town']),
    ServiceArea(id="model-town", name="Model Town", neighbours=['faisal-town', 'gulberg']),
    ServiceArea(id="gulberg", name="Gulberg", neighbours=['model-town', 'cantt']),
    ServiceArea(id="cantt", name="Cantt", neighbours=['gulberg', 'dha']),
    ServiceArea(id="dha", name="DHA", neighbours=['cantt']),
    ServiceArea(id="iqbal-town", name="Iqbal Town", neighbours=[]),
]
AREAS_BY_ID = {a.id: a for a in SERVICE_AREAS}
