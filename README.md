# Plivo Secure IVR Demo

This version follows the simpler working logic from the reference solution: outbound call → OTP → language menu → action menu, using Plivo XML elements, redirects, and DTMF handling.

## Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Create `.env` from `.env.example`.
3. Set `SERVER_URL` to your ngrok HTTPS URL.
4. Start the app:
   ```bash
   PORT=5001 python app.py
   ```
5. Start tunnel:
   ```bash
   ngrok http 5001
   ```

## Notes

- OTP is hardcoded as `1503`.
- Language menu: `1` English, `2` Spanish.
- Action menu: `1` play audio, `2` transfer to associate.
