import os
import re
from typing import Optional

import mysql.connector
from mysql.connector import Error as MySQLError
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
from spotipy.exceptions import SpotifyException

TRACK_URL_FILE = "track_urls.txt"
TRACK_ID_PATTERN = re.compile(r"(?:https?://open\.spotify\.com/track/|spotify:track:)([A-Za-z0-9]+)")


def extract_track_id(track_url: str) -> Optional[str]:
    """Extract a Spotify track ID from a URL/URI string."""
    match = TRACK_ID_PATTERN.search(track_url)
    return match.group(1) if match else None


def build_spotify_client() -> spotipy.Spotify:
    """Create an authenticated Spotipy client."""
    client_id = os.getenv("SPOTIFY_CLIENT_ID", "your_client_id")
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "your_client_secret")

    credentials = SpotifyClientCredentials(
        client_id=client_id,
        client_secret=client_secret,
    )
    return spotipy.Spotify(auth_manager=credentials)


def get_db_connection() -> mysql.connector.MySQLConnection:
    """Connect to MySQL."""
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "root"),
        database=os.getenv("MYSQL_DATABASE", "spotify_db"),
    )


def main() -> None:
    spotify_client = build_spotify_client()

    try:
        connection = get_db_connection()
        cursor = connection.cursor()
    except MySQLError as err:
        print(f"Database connection failed: {err}")
        return

    insert_query = """
        INSERT INTO spotify_tracks (track_name, artist, album, popularity, duration_minutes)
        VALUES (%s, %s, %s, %s, %s)
    """

    inserted_count = 0

    try:
        with open(TRACK_URL_FILE, "r", encoding="utf-8") as file:
            track_urls = [line.strip() for line in file if line.strip()]
    except FileNotFoundError:
        print(f"Input file not found: {TRACK_URL_FILE}")
        cursor.close()
        connection.close()
        return

    for track_url in track_urls:
        try:
            track_id = extract_track_id(track_url)
            if not track_id:
                raise ValueError("Invalid Spotify track URL format")

            track = spotify_client.track(track_id)
            track_name = track["name"]
            artist = track["artists"][0]["name"] if track.get("artists") else "Unknown"
            album = track["album"]["name"]
            popularity = track["popularity"]
            duration_minutes = round(track["duration_ms"] / 60000, 2)

            cursor.execute(
                insert_query,
                (track_name, artist, album, popularity, duration_minutes),
            )
            connection.commit()
            inserted_count += 1
            print(f"Inserted: {track_name} by {artist}")

        except ValueError as err:
            print(f"Skipping invalid URL '{track_url}': {err}")
        except SpotifyException as err:
            print(f"Spotify API error for URL '{track_url}': {err}")
        except MySQLError as err:
            print(f"Database insert failed for URL '{track_url}': {err}")
        except Exception as err:
            print(f"Unexpected error for URL '{track_url}': {err}")

    cursor.close()
    connection.close()
    print(f"Done. Inserted {inserted_count} track(s) into spotify_tracks.")


if __name__ == "__main__":
    main()
