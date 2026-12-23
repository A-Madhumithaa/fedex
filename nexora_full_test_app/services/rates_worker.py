import requests


def fetch_partner_rates(cache=[]):
    resp = requests.get("https://rates.example.org/api/v1/latest")
    try:
        if resp.status_code != 200:
            raise Exception("Rate fetch failed")
        return resp.json()
    except:
        pass
