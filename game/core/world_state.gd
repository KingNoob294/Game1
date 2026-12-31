class_name WorldState
extends RefCounted

var countries: Dictionary = {}
var regions: Dictionary = {}

func add_country(country: CountryState) -> Error:
    if country == null or not country.is_valid():
        return ERR_INVALID_PARAMETER
    if countries.has(country.country_id):
        return ERR_ALREADY_EXISTS
    countries[country.country_id] = country
    return OK

func add_region(region: RegionState) -> Error:
    if region == null or not region.is_valid():
        return ERR_INVALID_PARAMETER
    if regions.has(region.region_id):
        return ERR_ALREADY_EXISTS
    regions[region.region_id] = region
    return OK

func set_region_owner(region_id: String, country_id: String) -> Error:
    if not regions.has(region_id):
        return ERR_DOES_NOT_EXIST
    if not country_id.is_empty() and not countries.has(country_id):
        return ERR_DOES_NOT_EXIST
    regions[region_id].owner_id = country_id
    return OK

func get_region(region_id: String) -> RegionState:
    return regions.get(region_id) as RegionState

func get_country(country_id: String) -> CountryState:
    return countries.get(country_id) as CountryState
