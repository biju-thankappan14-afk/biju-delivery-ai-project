"""Hybrid Google Calendar + Microsoft 365 meeting service.

Google uses OAuth refresh-token credentials. Microsoft Graph uses application
(client-credentials) authentication. No credentials are stored in SQLite.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Iterable

import requests


def _csv(value: str | None) -> list[str]:
    return [x.strip() for x in (value or '').replace(';', ',').split(',') if x.strip()]


def _google_service():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    required = ['GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REFRESH_TOKEN']
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError('Missing Google Calendar settings: ' + ', '.join(missing))
    creds = Credentials(
        token=None,
        refresh_token=os.environ['GOOGLE_REFRESH_TOKEN'],
        token_uri='https://oauth2.googleapis.com/token',
        client_id=os.environ['GOOGLE_CLIENT_ID'],
        client_secret=os.environ['GOOGLE_CLIENT_SECRET'],
        scopes=['https://www.googleapis.com/auth/calendar'],
    )
    creds.refresh(Request())
    return build('calendar', 'v3', credentials=creds, cache_discovery=False)


def _graph_token() -> str:
    tenant = os.getenv('MS_TENANT_ID')
    client = os.getenv('MS_CLIENT_ID')
    secret = os.getenv('MS_CLIENT_SECRET')
    if not all([tenant, client, secret]):
        raise RuntimeError('Missing Microsoft settings: MS_TENANT_ID, MS_CLIENT_ID, MS_CLIENT_SECRET')
    r = requests.post(
        f'https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token',
        data={'client_id': client, 'client_secret': secret,
              'scope': 'https://graph.microsoft.com/.default',
              'grant_type': 'client_credentials'}, timeout=30)
    r.raise_for_status()
    return r.json()['access_token']


def _graph_headers():
    return {'Authorization': f'Bearer {_graph_token()}', 'Content-Type': 'application/json'}


def _graph_timezone(value: str) -> str:
    # Common IANA -> Windows time-zone aliases for Microsoft Graph.
    aliases = {'Asia/Kolkata': 'India Standard Time', 'Europe/London': 'GMT Standard Time',
               'Europe/Berlin': 'W. Europe Standard Time', 'Europe/Munich': 'W. Europe Standard Time',
               'America/New_York': 'Eastern Standard Time', 'America/Chicago': 'Central Standard Time',
               'America/Denver': 'Mountain Standard Time', 'America/Los_Angeles': 'Pacific Standard Time',
               'UTC': 'UTC'}
    return aliases.get(value, value)


def check_google_availability(emails: Iterable[str], start_iso: str, end_iso: str, timezone_name='UTC'):
    service = _google_service()
    body = {'timeMin': start_iso, 'timeMax': end_iso, 'timeZone': timezone_name,
            'items': [{'id': e} for e in emails]}
    result = service.freebusy().query(body=body).execute()
    return {email: result.get('calendars', {}).get(email, {}).get('busy', []) for email in emails}


def check_outlook_availability(organizer_mailbox: str, emails: Iterable[str], start_iso: str, end_iso: str,
                               timezone_name='UTC'):
    # Graph getSchedule supports a maximum of 20 entities per request.
    emails = list(emails)
    if len(emails) > 20:
        raise ValueError('Microsoft Graph getSchedule supports up to 20 people per request.')
    payload = {'schedules': emails, 'startTime': {'dateTime': start_iso, 'timeZone': _graph_timezone(timezone_name)},
               'endTime': {'dateTime': end_iso, 'timeZone': _graph_timezone(timezone_name)},
               'availabilityViewInterval': 15}
    r = requests.post(f'https://graph.microsoft.com/v1.0/users/{organizer_mailbox}/calendar/getSchedule',
                      headers=_graph_headers(), json=payload, timeout=30)
    r.raise_for_status()
    return {item['scheduleId']: item.get('scheduleItems', []) for item in r.json().get('value', [])}


def create_google_event(calendar_id: str, title: str, description: str, start_iso: str,
                        end_iso: str, timezone_name: str, attendees: Iterable[str],
                        room_email: str | None = None):
    service = _google_service()
    people = list(dict.fromkeys([*attendees, *([room_email] if room_email else [])]))
    event = {'summary': title, 'description': description,
             'start': {'dateTime': start_iso, 'timeZone': timezone_name},
             'end': {'dateTime': end_iso, 'timeZone': timezone_name},
             'attendees': [{'email': e, 'resource': bool(room_email and e == room_email)} for e in people]}
    return service.events().insert(calendarId=calendar_id, body=event,
                                   sendUpdates='all').execute()


def create_outlook_event(organizer_mailbox: str, title: str, description: str,
                         start_iso: str, end_iso: str, timezone_name: str,
                         attendees: Iterable[str], room_email: str | None = None):
    people = list(dict.fromkeys([*attendees, *([room_email] if room_email else [])]))
    payload = {
        'subject': title, 'body': {'contentType': 'Text', 'content': description},
        'start': {'dateTime': start_iso, 'timeZone': _graph_timezone(timezone_name)},
        'end': {'dateTime': end_iso, 'timeZone': _graph_timezone(timezone_name)},
        'attendees': [{'emailAddress': {'address': e},
                       'type': 'resource' if room_email and e == room_email else 'required'}
                      for e in people],
        'responseRequested': True,
    }
    url = f'https://graph.microsoft.com/v1.0/users/{organizer_mailbox}/events'
    r = requests.post(url, headers=_graph_headers(), json=payload, timeout=30)
    r.raise_for_status()
    return r.json()


def provider_configured(provider: str) -> bool:
    if provider.lower() == 'google':
        return all(os.getenv(k) for k in ['GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET', 'GOOGLE_REFRESH_TOKEN'])
    if provider.lower() == 'outlook':
        return all(os.getenv(k) for k in ['MS_TENANT_ID', 'MS_CLIENT_ID', 'MS_CLIENT_SECRET'])
    return False
