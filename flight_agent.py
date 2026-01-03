import json
import urllib3
import os
from datetime import datetime, timedelta

http = urllib3.PoolManager()

# Global variable to cache access token
access_token_cache = {
    'token': None,
    'expires_at': None
}

def lambda_handler(event, context):
    """
    Lambda function for Bedrock Agent to query Amadeus API for flight pricing
    """
    print(f"Received event: {json.dumps(event)}")
    
    try:
        # Extract Bedrock Agent parameters
        agent = event.get('agent', '')
        action_group = event.get('actionGroup', '')
        api_path = event.get('apiPath', '')
        http_method = event.get('httpMethod', '')
        parameters = event.get('parameters', [])
        
        # Convert parameters list to dictionary
        params = {param['name']: param['value'] for param in parameters}
        
        # Get API credentials from environment variables
        api_key = os.environ.get('AMADEUS_API_KEY')
        api_secret = os.environ.get('AMADEUS_API_SECRET')
        
        if not api_key or not api_secret:
            return format_bedrock_response(event, 500, {"error": "Amadeus API credentials not configured"})
        
        # Get access token
        access_token = get_access_token(api_key, api_secret)
        
        if not access_token:
            return format_bedrock_response(event, 500, {"error": "Failed to obtain access token"})
        
        # Route to appropriate function based on apiPath
        if api_path == '/searchFlights':
            result = search_flights(params, access_token)
        elif api_path == '/getFlightPrice':
            result = get_flight_price(params, access_token)
        elif api_path == '/getCheapestDates':
            result = get_cheapest_dates(params, access_token)
        elif api_path == '/getFlightInspiration':
            result = get_flight_inspiration(params, access_token)
        elif api_path == '/searchAirports':
            result = search_airports(params, access_token)
        else:
            result = {"error": f"Unknown API path: {api_path}"}
        
        return format_bedrock_response(event, 200, result)
    
    except Exception as e:
        print(f"Error in lambda_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return format_bedrock_response(event, 500, {"error": str(e)})


def get_access_token(api_key, api_secret):
    """
    Get Amadeus API access token with caching
    """
    global access_token_cache
    
    try:
        # Check if we have a valid cached token
        if access_token_cache['token'] and access_token_cache['expires_at']:
            if datetime.now() < access_token_cache['expires_at']:
                print("Using cached access token")
                return access_token_cache['token']
        
        # Get new token
        print("Requesting new access token")
        url = "https://test.api.amadeus.com/v1/security/oauth2/token"
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        
        body = {
            'grant_type': 'client_credentials',
            'client_id': api_key,
            'client_secret': api_secret
        }
        
        # Encode body as URL form data
        encoded_body = '&'.join([f"{k}={v}" for k, v in body.items()])
        
        response = http.request('POST', url, headers=headers, body=encoded_body)
        
        if response.status == 200:
            data = json.loads(response.data.decode('utf-8'))
            token = data.get('access_token')
            expires_in = data.get('expires_in', 1799)
            
            # Cache the token
            access_token_cache['token'] = token
            access_token_cache['expires_at'] = datetime.now() + timedelta(seconds=expires_in - 60)
            
            return token
        else:
            print(f"Failed to get access token: {response.status}")
            print(f"Response: {response.data.decode('utf-8')}")
            return None
    
    except Exception as e:
        print(f"Error getting access token: {str(e)}")
        return None


def search_flights(params, access_token):
    """
    Search for flight offers between two cities
    """
    try:
        origin = params.get('originLocationCode')
        destination = params.get('destinationLocationCode')
        departure_date = params.get('departureDate')
        adults = params.get('adults', '1')
        return_date = params.get('returnDate')
        max_results = params.get('max', '10')
        non_stop = params.get('nonStop', 'false')
        currency = params.get('currencyCode', 'USD')
        
        if not origin or not destination or not departure_date:
            return {"error": "originLocationCode, destinationLocationCode, and departureDate are required"}
        
        url = "https://test.api.amadeus.com/v2/shopping/flight-offers"
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        query_params = {
            'originLocationCode': origin,
            'destinationLocationCode': destination,
            'departureDate': departure_date,
            'adults': adults,
            'max': max_results,
            'currencyCode': currency,
            'nonStop': non_stop
        }
        
        if return_date:
            query_params['returnDate'] = return_date
        
        query_string = '&'.join([f"{k}={v}" for k, v in query_params.items()])
        full_url = f"{url}?{query_string}"
        
        print(f"Calling Amadeus API: {full_url}")
        response = http.request('GET', full_url, headers=headers)
        
        if response.status == 200:
            data = json.loads(response.data.decode('utf-8'))
            return format_flight_search_response(data)
        else:
            error_data = response.data.decode('utf-8')
            print(f"Amadeus API error: {error_data}")
            return {"error": f"API request failed with status {response.status}", "details": error_data}
    
    except Exception as e:
        print(f"Error in search_flights: {str(e)}")
        return {"error": f"Error searching flights: {str(e)}"}


def get_flight_price(params, access_token):
    """
    Get detailed pricing for a specific flight offer
    """
    try:
        flight_offer = params.get('flightOffer')
        
        if not flight_offer:
            return {"error": "flightOffer parameter is required"}
        
        url = "https://test.api.amadeus.com/v1/shopping/flight-offers/pricing"
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        if isinstance(flight_offer, str):
            flight_offer = json.loads(flight_offer)
        
        body = {
            "data": {
                "type": "flight-offers-pricing",
                "flightOffers": [flight_offer]
            }
        }
        
        response = http.request('POST', url, headers=headers, body=json.dumps(body))
        
        if response.status == 200:
            return json.loads(response.data.decode('utf-8'))
        else:
            error_data = response.data.decode('utf-8')
            return {"error": f"API request failed with status {response.status}", "details": error_data}
    
    except Exception as e:
        print(f"Error in get_flight_price: {str(e)}")
        return {"error": f"Error getting flight price: {str(e)}"}


def get_cheapest_dates(params, access_token):
    """
    Find the cheapest dates to travel between two cities
    """
    try:
        origin = params.get('origin')
        destination = params.get('destination')
        departure_date = params.get('departureDate')
        one_way = params.get('oneWay', 'false')
        
        if not origin or not destination:
            return {"error": "origin and destination are required"}
        
        url = "https://test.api.amadeus.com/v1/shopping/flight-dates"
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        query_params = {
            'origin': origin,
            'destination': destination,
            'oneWay': one_way
        }
        
        if departure_date:
            query_params['departureDate'] = departure_date
        
        query_string = '&'.join([f"{k}={v}" for k, v in query_params.items()])
        full_url = f"{url}?{query_string}"
        
        response = http.request('GET', full_url, headers=headers)
        
        if response.status == 200:
            return json.loads(response.data.decode('utf-8'))
        else:
            error_data = response.data.decode('utf-8')
            return {"error": f"API request failed with status {response.status}", "details": error_data}
    
    except Exception as e:
        print(f"Error in get_cheapest_dates: {str(e)}")
        return {"error": f"Error getting cheapest dates: {str(e)}"}


def get_flight_inspiration(params, access_token):
    """
    Get flight destination inspiration based on origin and budget
    """
    try:
        origin = params.get('origin')
        max_price = params.get('maxPrice')
        departure_date = params.get('departureDate')
        
        if not origin:
            return {"error": "origin is required"}
        
        url = "https://test.api.amadeus.com/v1/shopping/flight-destinations"
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        query_params = {
            'origin': origin
        }
        
        if max_price:
            query_params['maxPrice'] = max_price
        
        if departure_date:
            query_params['departureDate'] = departure_date
        
        query_string = '&'.join([f"{k}={v}" for k, v in query_params.items()])
        full_url = f"{url}?{query_string}"
        
        response = http.request('GET', full_url, headers=headers)
        
        if response.status == 200:
            return json.loads(response.data.decode('utf-8'))
        else:
            error_data = response.data.decode('utf-8')
            return {"error": f"API request failed with status {response.status}", "details": error_data}
    
    except Exception as e:
        print(f"Error in get_flight_inspiration: {str(e)}")
        return {"error": f"Error getting flight inspiration: {str(e)}"}


def search_airports(params, access_token):
    """
    Search for airports by city name or code
    """
    try:
        keyword = params.get('keyword')
        
        if not keyword:
            return {"error": "keyword parameter is required"}
        
        url = "https://test.api.amadeus.com/v1/reference-data/locations"
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        query_params = {
            'keyword': keyword,
            'subType': 'AIRPORT,CITY'
        }
        
        query_string = '&'.join([f"{k}={v}" for k, v in query_params.items()])
        full_url = f"{url}?{query_string}"
        
        response = http.request('GET', full_url, headers=headers)
        
        if response.status == 200:
            return json.loads(response.data.decode('utf-8'))
        else:
            error_data = response.data.decode('utf-8')
            return {"error": f"API request failed with status {response.status}", "details": error_data}
    
    except Exception as e:
        print(f"Error in search_airports: {str(e)}")
        return {"error": f"Error searching airports: {str(e)}"}


def format_flight_search_response(data):
    """
    Format flight search response to be more readable
    """
    try:
        if 'data' not in data:
            return data
        
        formatted_offers = []
        
        for offer in data['data'][:10]:
            try:
                itineraries = offer.get('itineraries', [])
                price = offer.get('price', {})
                
                formatted_offer = {
                    'id': offer.get('id'),
                    'price': {
                        'total': price.get('total'),
                        'currency': price.get('currency'),
                        'base': price.get('base'),
                        'fees': price.get('fees', [])
                    },
                    'itineraries': []
                }
                
                for itinerary in itineraries:
                    segments = itinerary.get('segments', [])
                    formatted_segments = []
                    
                    for segment in segments:
                        formatted_segments.append({
                            'departure': {
                                'airport': segment.get('departure', {}).get('iataCode'),
                                'time': segment.get('departure', {}).get('at')
                            },
                            'arrival': {
                                'airport': segment.get('arrival', {}).get('iataCode'),
                                'time': segment.get('arrival', {}).get('at')
                            },
                            'carrierCode': segment.get('carrierCode'),
                            'flightNumber': segment.get('number'),
                            'aircraft': segment.get('aircraft', {}).get('code'),
                            'duration': segment.get('duration')
                        })
                    
                    formatted_offer['itineraries'].append({
                        'duration': itinerary.get('duration'),
                        'segments': formatted_segments
                    })
                
                formatted_offers.append(formatted_offer)
            except Exception as e:
                print(f"Error formatting offer: {str(e)}")
                continue
        
        return {
            'offers': formatted_offers,
            'meta': data.get('meta', {}),
            'dictionaries': data.get('dictionaries', {})
        }
    
    except Exception as e:
        print(f"Error in format_flight_search_response: {str(e)}")
        return data


def format_bedrock_response(event, status_code, body):
    """
    Format response according to Bedrock Agent requirements
    """
    try:
        response = {
            'messageVersion': '1.0',
            'response': {
                'actionGroup': event.get('actionGroup', ''),
                'apiPath': event.get('apiPath', ''),
                'httpMethod': event.get('httpMethod', ''),
                'httpStatusCode': status_code,
                'responseBody': {
                    'application/json': {
                        'body': json.dumps(body)
                    }
                }
            }
        }
        
        print(f"Formatted response: {json.dumps(response)}")
        return response
    
    except Exception as e:
        print(f"Error formatting Bedrock response: {str(e)}")
        # Return a basic error response if formatting fails
        return {
            'messageVersion': '1.0',
            'response': {
                'actionGroup': '',
                'apiPath': '',
                'httpMethod': '',
                'httpStatusCode': 500,
                'responseBody': {
                    'application/json': {
                        'body': json.dumps({"error": f"Response formatting error: {str(e)}"})
                    }
                }
            }
        }