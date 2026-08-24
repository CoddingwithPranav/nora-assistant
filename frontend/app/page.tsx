"use client";

import { useCallback, useState } from "react";

import Composer from "@/components/composer/Composer";
import AppShell from "@/components/layout/AppShell";
import Sidebar from "@/components/sidebar/Sidebar";
import TopBar from "@/components/chrome/TopBar";
import Transcript from "@/components/transcript/Transcript";
import ErrorBanner from "@/components/ui/ErrorBanner";
import VoiceOverlay from "@/components/voice/VoiceOverlay";
import { useAudioLevel } from "@/hooks/useAudioLevel";
import { useChatStream } from "@/hooks/useChatStream";
import { useConversations } from "@/hooks/useConversations";
import { useMicDevices } from "@/hooks/useMicDevices";
import { useServerStatus } from "@/hooks/useServerStatus";
import { useTranscript } from "@/hooks/useTranscript";
import { useVoiceSession } from "@/hooks/useVoiceSession";

export default function Home() {
  const [error, setError] = useState("");
  const [overlayOpen, setOverlayOpen] = useState(false);

  const status = useServerStatus();
  const devices = useMicDevices();
  const transcript = useTranscript();

  const conversations = useConversations({
    onMessages: transcript.reset,
    onError: setError,
  });

  const onConversation = useCallback(
    (id: string) => conversations.setActive(id),
    [conversations],
  );

  const chat = useChatStream({
    transcript,
    conversationIdRef: conversations.activeIdRef,
    onConversation,
    onSettled: conversations.refresh,
    onError: setError,
  });

  const voice = useVoiceSession({
    transcript,
    conversationIdRef: conversations.activeIdRef,
    deviceId: devices.deviceId,
    onConversation,
    onConversationUpdated: conversations.refresh,
    // Mic labels only materialise once permission is granted.
    onStarted: devices.refresh,
    onError: setError,
  });

  // One AudioContext for the whole page: the header badge and the overlay orb
  // read the same analyser output rather than each tapping the streams.
  const audio = useAudioLevel(voice.micStream, voice.remoteStream, voice.state);

  const toggleVoice = () => {
    if (voice.active) {
      voice.stop();
      setOverlayOpen(false);
      return;
    }
    setError("");
    setOverlayOpen(true);
    voice.start();
  };

  const caption =
    voice.state === "speaking" || voice.state === "thinking"
      ? transcript.lastOf("assistant")
      : transcript.lastOf("user");

  return (
    <AppShell
      sidebar={
        <Sidebar
          conversations={conversations}
          status={status}
          voiceState={voice.state}
        />
      }
    >
      <TopBar
        voiceState={voice.state}
        voiceActive={voice.active}
        audio={audio}
        devices={devices}
        onToggleVoice={toggleVoice}
        onExpandOrb={() => setOverlayOpen(true)}
      />

      <Transcript transcript={transcript} />

      {error && <ErrorBanner message={error} onDismiss={() => setError("")} />}

      <Composer sending={chat.sending} onSend={chat.send} />

      {voice.active && overlayOpen && (
        <VoiceOverlay
          state={voice.state}
          audio={audio}
          caption={caption}
          onClose={() => setOverlayOpen(false)}
        />
      )}

      <audio ref={voice.audioRef} autoPlay hidden />
    </AppShell>
  );
}
