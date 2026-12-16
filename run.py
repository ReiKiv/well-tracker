"""Development launcher. LAN: python run.py  (binds 0.0.0.0:7860)."""
from app import create_app

app = create_app()

if __name__ == "__main__":
    print("Well Tracker on http://0.0.0.0:7860")
    app.run(host="0.0.0.0", port=7860, debug=False)
