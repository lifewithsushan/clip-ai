import json
import httpx
from config import settings


async def publish_youtube(video_path: str, title: str, description: str, tags: list[str], token: dict) -> dict:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = Credentials.from_authorized_user_info(token)
    service = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {"title": title, "description": description, "tags": tags, "categoryId": "22"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)
    response = request.execute()
    return {"platform": "youtube", "id": response["id"], "url": f"https://youtube.com/watch?v={response['id']}"}


async def publish_tiktok(video_path: str, title: str, token: dict) -> dict:
    video_url = f"{settings.base_url}/output/{video_path.split('/output/')[1]}"
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://open-api.tiktok.com/share/video/upload/",
            json={"access_token": token["access_token"], "video_url": video_url, "caption": title},
        )
        data = resp.json()
        return {"platform": "tiktok", "id": data.get("data", {}).get("share_id", ""), "url": ""}


async def publish_instagram(video_path: str, caption: str, token: dict) -> dict:
    async with httpx.AsyncClient() as client:
        page = await client.get(f"https://graph.instagram.com/me?access_token={token['access_token']}")
        user_id = page.json().get("id", "")
        media = await client.post(
            f"https://graph.instagram.com/{user_id}/media",
            data={"media_type": "VIDEO", "video_url": f"{settings.base_url}/output/{video_path.split('/output/')[1]}", "caption": caption, "access_token": token["access_token"]},
        )
        creation_id = media.json().get("id", "")
        if creation_id:
            await client.post(
                f"https://graph.instagram.com/{user_id}/media_publish",
                data={"creation_id": creation_id, "access_token": token["access_token"]},
            )
        return {"platform": "instagram", "id": creation_id, "url": ""}
