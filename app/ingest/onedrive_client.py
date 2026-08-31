from __future__ import annotations

from typing import Any

import requests


class OneDriveClient:
    def __init__(self, tenant_id: str, client_id: str, client_secret: str, drive_id: str):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.drive_id = drive_id
        self._token: str | None = None

    def _get_token(self) -> str:
        if self._token:
            return self._token
        token_url = f'https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token'
        res = requests.post(
            token_url,
            data={
                'client_id': self.client_id,
                'client_secret': self.client_secret,
                'grant_type': 'client_credentials',
                'scope': 'https://graph.microsoft.com/.default',
            },
            timeout=30,
        )
        res.raise_for_status()
        self._token = res.json()['access_token']
        return self._token

    def list_pdfs(self, folder_path: str) -> list[dict[str, Any]]:
        headers = {'Authorization': f'Bearer {self._get_token()}'}
        url = f'https://graph.microsoft.com/v1.0/drives/{self.drive_id}/root:{folder_path}:/children'
        res = requests.get(url, headers=headers, timeout=30)
        res.raise_for_status()
        return [item for item in res.json().get('value', []) if item.get('name', '').lower().endswith('.pdf')]

    def download_file(self, item_id: str) -> bytes:
        headers = {'Authorization': f'Bearer {self._get_token()}'}
        url = f'https://graph.microsoft.com/v1.0/drives/{self.drive_id}/items/{item_id}/content'
        res = requests.get(url, headers=headers, timeout=60)
        res.raise_for_status()
        return res.content
