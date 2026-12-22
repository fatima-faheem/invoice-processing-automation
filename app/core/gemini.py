
from fastapi import HTTPException, Request


# Provide Gemini client
def get_gemini_client(request: Request):
    client = request.app.state.gemini_client

    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Invoice extraction service is unavailable."
        )

    return client
