import argparse
import os
import shutil

from database import FaceDatabase
from rekognition_service import RekognitionService


PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))


def _rm(path: str):
    if not os.path.exists(path):
        return
    if os.path.isdir(path):
        shutil.rmtree(path)
    else:
        os.remove(path)


def reset_local():
    db1 = os.path.join(PROJECT_DIR, "face_database.db")
    db2 = os.path.join(PROJECT_DIR, "faces.db")
    uploads_faces = os.path.join(PROJECT_DIR, "uploads", "faces")

    _rm(db1)
    _rm(db2)

    # wipe cached face thumbnails / embeddings
    if os.path.isdir(uploads_faces):
        for name in os.listdir(uploads_faces):
            p = os.path.join(uploads_faces, name)
            try:
                _rm(p)
            except Exception:
                pass

    # optional runtime artifacts
    _rm(os.path.join(PROJECT_DIR, "server.pid"))
    # keep server.log by default (useful), but remove if present and user wants clean:
    # _rm(os.path.join(PROJECT_DIR, "server.log"))

    # recreate DB schema
    FaceDatabase(db_path="face_database.db")
    print("✅ Local reset complete: DBs removed + schema recreated, uploads/faces cleared")


def reset_aws_collection():
    try:
        svc = RekognitionService()
        ok = svc.reset_collection()
        if ok:
            print("✅ AWS collection reset complete")
        else:
            print("❌ AWS collection reset failed")
    except Exception as e:
        print(f"❌ AWS reset failed: {e}")


def main():
    parser = argparse.ArgumentParser(description="Hard reset local DB + uploads + optional AWS Rekognition collection.")
    parser.add_argument("--local-only", action="store_true", help="Only reset local DB and uploads (skip AWS collection reset).")
    args = parser.parse_args()

    reset_local()
    if not args.local_only:
        reset_aws_collection()


if __name__ == "__main__":
    main()


