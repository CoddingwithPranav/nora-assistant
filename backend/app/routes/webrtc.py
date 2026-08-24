"""WebRTC negotiation. One peer connection per hands-free voice session."""

import asyncio

from aiortc import RTCPeerConnection, RTCSessionDescription
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app import history, voice
from app.db import get_session
from app.schemas import WebRTCAnswer, WebRTCOffer

router = APIRouter(prefix="/api/v1/webrtc", tags=["webrtc"])


@router.post("/offer", response_model=WebRTCAnswer)
async def offer(payload: WebRTCOffer, session: AsyncSession = Depends(get_session)):
    conversation = await history.resolve_conversation(session, payload.conversation_id)

    pc = RTCPeerConnection()
    tts_track = voice.QueueAudioTrack()
    voice_session = voice.VoiceSession(
        pc=pc, tts_track=tts_track, conversation_id=conversation.id
    )
    voice.sessions.add(voice_session)

    @pc.on("track")
    def on_track(track):
        if track.kind == "audio":
            voice_session.audio_task = asyncio.create_task(
                voice.consume_audio(voice_session, track)
            )

    @pc.on("datachannel")
    def on_datachannel(channel):
        voice_session.data_channel = channel
        voice_session.send_event(
            {"type": "conversation", "id": str(voice_session.conversation_id)}
        )
        voice_session.send_event({"type": "status", "state": voice_session.state})

    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        if pc.connectionState in {"failed", "closed", "disconnected"}:
            await voice.close_session(voice_session)

    await pc.setRemoteDescription(
        RTCSessionDescription(sdp=payload.sdp, type=payload.type)
    )

    audio_transceiver = next(
        (t for t in pc.getTransceivers() if t.kind == "audio"), None
    )
    if audio_transceiver:
        audio_transceiver.sender.replaceTrack(tts_track)
        audio_transceiver.direction = "sendrecv"

    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)

    return WebRTCAnswer(
        sdp=pc.localDescription.sdp,
        type=pc.localDescription.type,
        conversation_id=conversation.id,
    )
