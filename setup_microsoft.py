"""Step 3: connect your institute Outlook calendar + Teams meetings.

Needs the Application (client) ID and Directory (tenant) ID of the app you
registered in the Microsoft Entra / Azure portal (README, part C).
You sign in on microsoft.com with a short code; no password is typed here.
"""
import msal
import requests

import secrets_util
from agent.outlook_cal import SCOPES

current = secrets_util.load()
client_id = input(f"Application (client) ID [{current.get('MS_CLIENT_ID', '')}]: ").strip() or current.get("MS_CLIENT_ID")
tenant = input(f"Directory (tenant) ID [{current.get('MS_TENANT', 'organizations')}]: ").strip() or current.get("MS_TENANT", "organizations")
if not client_id:
    raise SystemExit("Client ID is required. See README part C.")

app = msal.PublicClientApplication(client_id, authority=f"https://login.microsoftonline.com/{tenant}")
flow = app.initiate_device_flow(scopes=SCOPES)
if "user_code" not in flow:
    raise SystemExit(f"Could not start sign-in: {flow.get('error_description', flow)}")
print("\n" + flow["message"] + "\n")
result = app.acquire_token_by_device_flow(flow)
if "access_token" not in result:
    print("Sign-in failed:", result.get("error_description", result))
    print("\nIf it says 'admin approval required' or 'AADSTS65001', your institute IT must approve the app.")
    raise SystemExit(1)

me = requests.get("https://graph.microsoft.com/v1.0/me",
                  headers={"Authorization": "Bearer " + result["access_token"]}, timeout=30).json()
print("Signed in as:", me.get("displayName"))
secrets_util.update({"MS_CLIENT_ID": client_id, "MS_TENANT": tenant, "MS_REFRESH_TOKEN": result["refresh_token"]})
print("Outlook / Teams is connected. (Re-run this script if it stops working after ~90 days.)")
