import requests
from bs4 import BeautifulSoup
import re
from dotenv import load_dotenv
import os
import functions_framework
from flask import Response

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
    'Referer': 'https://my.socialtoaster.com/st/campaign_signup/?key=BROADWAY&source=iframe&login=1',
    'Origin': 'https://my.socialtoaster.com',
    'Content-Type': 'application/x-www-form-urlencoded'
}
DEFAULT_SHOW_LIST = ["The Outsiders", "Buena Vista Social Club", "Mamma Mia!", "Maybe Happy Ending", "Oh, Mary!", "Heathers"]
login_url = "https://my.socialtoaster.com/st/campaign_login_email/?key=BROADWAY"
lottery_select_url = "https://my.socialtoaster.com/st/lottery_select/?key=BROADWAY&source=iframe"
lottery_enter_url = "https://my.socialtoaster.com/st/lottery_enter/"

def getCsrfToken(response):
    soup = BeautifulSoup(response.text, 'html.parser')
    csrf_token_input = soup.find('input', {'name': 'csrfmiddlewaretoken'})
    if csrf_token_input:
        csrfmiddlewaretoken = csrf_token_input['value']
    else:
        print("CSRF token not found. The request will likely fail.")
        csrfmiddlewaretoken = None
    return csrfmiddlewaretoken

@functions_framework.http
def sign_up_for_lottery(request):
    email = request.args.get('email')
    password = request.args.get('password')
    show_list = request.args.getlist('show_list')
    if not email:
        return 'No email provided in request args.', 400
    if not password:
        return 'No password provided in request args.', 400
    if not show_list:
        return 'No show list.', 400
        # show_list = DEFAULT_SHOW_LIST
    with requests.Session() as s:
        login_page = s.get(login_url, headers=headers)
        csrfmiddlewaretoken = getCsrfToken(login_page)
        login_payload = {
            "csrfmiddlewaretoken": csrfmiddlewaretoken,
            "key": "BROADWAY",
            "source": "iframe",
            "email": email,
            "password": password
        }
        login_response = s.post(login_url, login_payload, headers=headers)

        lottery_list_page = s.get(lottery_select_url)
        lottery_select_csrf_token = getCsrfToken(lottery_list_page)
        soup = BeautifulSoup(lottery_list_page.text, 'html.parser')

        lottery_block_events = soup.find(id="lottery_block_events")
        show_elements = lottery_block_events.find_all(class_=['lottery_show', 'st_style_page_text_border'])
        response_data = {}
        for element in show_elements:
            if len(element.find_all(class_= ["lottery_show_title"])) == 1:
                show_name = element.find_all(class_= ["lottery_show_title"])[0].get_text(strip=True)
                if show_name in show_list:
                    show_code = re.search(r'#event-(\d+)', element.attrs["onclick"]).group(1)
                    lottery_already_entered = False
                    for el in element.select(".lottery_show_button.lottery_show_item.st_last"):
                        if "display:none;" in el.get('style', ''):
                            lottery_already_entered = True
                    if lottery_already_entered:
                        print("Already entered lottery for ", show_name)
                        response_data[show_name] = "Already entered"
                        continue
                    payload = {
                        "event_id": show_code,
                        "tickets": 2,
                        "key": "BROADWAY",
                        "csrfmiddlewaretoken": lottery_select_csrf_token
                    }
                    lottery_enter_response = s.post(lottery_enter_url, payload, headers=headers)
                    if lottery_enter_response.status_code == 200:
                        response_data[show_name] = "Entered lottery"
                        print("Entered lottery for ", show_name, " with event id ", show_code)
                    else:
                        response_data[show_name] = "Error entering lottery"
                        print("Error entering lottery for ", show_name, " with error ", lottery_enter_response.status_code)
        
        return response_data
