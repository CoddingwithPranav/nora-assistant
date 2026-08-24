"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { negotiateWebRTC } from "@/lib/api";
import type { TranscriptController } from "@/hooks/useTranscript";
import type { VoiceEvent, VoiceState } from "@/lib/types";

type Options = {
  transcript: TranscriptController;
  conversationIdRef: React.RefObject<string | null>;
  deviceId: string;
  onConversation: (id: string) => void;
  onConversationUpdated: () => void;
  onStarted: () => void;
  onError: (message: string) => void;
};

export type VoiceSession = {
  state: VoiceState;
  active: boolean;
  micStream: MediaStream | null;
  remoteStream: MediaStream | null;
  audioRef: React.RefObject<HTMLAudioElement | null>;
  start: () => Promise<void>;
  stop: () => void;
};

const DEAD_STATES = ["failed", "closed", "disconnected"];

/** Hands-free voice: mic capture, WebRTC negotiation, and the event channel. */
export function useVoiceSession({
  transcript,
  conversationIdRef,
  deviceId,
  onConversation,
  onConversationUpdated,
  onStarted,
  onError,
}: Options): VoiceSession {
  const [state, setState] = useState<VoiceState>("off");
  // State rather than refs: the orb re-taps its analysers when these change.
  const [micStream, setMicStream] = useState<MediaStream | null>(null);
  const [remoteStream, setRemoteStream] = useState<MediaStream | null>(null);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const dcRef = useRef<RTCDataChannel | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const stop = useCallback(() => {
    dcRef.current?.close();
    pcRef.current?.close();
    streamRef.current?.getTracks().forEach((track) => track.stop());
    dcRef.current = null;
    pcRef.current = null;
    streamRef.current = null;
    setMicStream(null);
    setRemoteStream(null);
    transcript.dropStreaming();
    setState("off");
  }, [transcript]);

  const handleEvent = useCallback(
    (event: VoiceEvent) => {
      switch (event.type) {
        case "status":
          if (event.state) setState(event.state);
          break;
        case "transcript":
          if (event.text) {
            transcript.push({ role: "user", content: event.text, source: "voice" });
          }
          break;
        case "delta":
          transcript.appendDelta(event.text ?? "", "voice");
          break;
        case "assistant":
          transcript.endStreaming();
          break;
        case "barge_in":
          // Nora was cut off mid-sentence; drop the partial bubble.
          transcript.dropStreaming();
          break;
        case "conversation":
          if (event.id) onConversation(event.id);
          break;
        case "conversation_updated":
          onConversationUpdated();
          break;
        case "error":
          onError(event.message ?? "Voice error");
          break;
      }
    },
    [onConversation, onConversationUpdated, onError, transcript],
  );

  const start = useCallback(async () => {
    setState("connecting");

    try {
      const mic = await navigator.mediaDevices.getUserMedia({
        audio: {
          // Echo cancellation is load-bearing: without it the mic hears Nora
          // and the server's barge-in detector fires on her own voice.
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
          ...(deviceId ? { deviceId: { exact: deviceId } } : {}),
        },
      });
      streamRef.current = mic;
      setMicStream(mic);
      onStarted();

      const pc = new RTCPeerConnection();
      pcRef.current = pc;
      pc.addTransceiver(mic.getAudioTracks()[0], { direction: "sendrecv" });

      const remote = new MediaStream();
      setRemoteStream(remote);
      pc.ontrack = (event) => {
        remote.addTrack(event.track);
        if (audioRef.current) {
          audioRef.current.srcObject = remote;
          audioRef.current.play().catch(() => undefined);
        }
      };

      const dc = pc.createDataChannel("events");
      dcRef.current = dc;
      dc.onmessage = (event) => handleEvent(JSON.parse(event.data) as VoiceEvent);

      pc.onconnectionstatechange = () => {
        if (DEAD_STATES.includes(pc.connectionState)) stop();
      };

      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      await waitForIceGathering(pc);

      const answer = await negotiateWebRTC(
        pc.localDescription,
        conversationIdRef.current,
      );
      await pc.setRemoteDescription(answer);
      onConversation(answer.conversation_id);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not start voice");
      stop();
    }
  }, [
    conversationIdRef,
    deviceId,
    handleEvent,
    onConversation,
    onError,
    onStarted,
    stop,
  ]);

  // Tear the session down if the page goes away mid-call.
  useEffect(
    () => () => {
      dcRef.current?.close();
      pcRef.current?.close();
      streamRef.current?.getTracks().forEach((track) => track.stop());
    },
    [],
  );

  return {
    state,
    active: state !== "off",
    micStream,
    remoteStream,
    audioRef,
    start,
    stop,
  };
}

/** Trickle ICE is not wired up, so wait for a complete candidate set. */
function waitForIceGathering(pc: RTCPeerConnection) {
  if (pc.iceGatheringState === "complete") return Promise.resolve();
  return new Promise<void>((resolve) => {
    const check = () => {
      if (pc.iceGatheringState === "complete") {
        pc.removeEventListener("icegatheringstatechange", check);
        resolve();
      }
    };
    pc.addEventListener("icegatheringstatechange", check);
    setTimeout(resolve, 2500);
  });
}
