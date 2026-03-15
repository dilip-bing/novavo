import { useEffect, useRef } from "react";

export default function CameraFeed({ onFrame, disabled }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const streamRef = useRef(null);
  const intervalRef = useRef(null);

  useEffect(() => {
    let mounted = true;

    const initCamera = async () => {
      if (disabled) return;
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
          audio: false,
        });

        if (!mounted) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }

        intervalRef.current = setInterval(() => {
          if (!videoRef.current || !canvasRef.current || !onFrame) return;
          const video = videoRef.current;
          const canvas = canvasRef.current;

          if (!video.videoWidth || !video.videoHeight) return;

          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;

          const context = canvas.getContext("2d");
          if (!context) return;

          context.drawImage(video, 0, 0, canvas.width, canvas.height);
          const dataUrl = canvas.toDataURL("image/jpeg", 0.7);
          const imageBase64 = dataUrl.split(",")[1];

          onFrame({ image_base64: imageBase64, mime_type: "image/jpeg" });
        }, 2000);
      } catch (error) {
        console.error("Camera access failed:", error);
      }
    };

    initCamera();

    return () => {
      mounted = false;
      if (intervalRef.current) clearInterval(intervalRef.current);
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, [onFrame, disabled]);

  return (
    <div className="camera-panel">
      <h3>Live Camera</h3>
      <video ref={videoRef} autoPlay playsInline muted className="camera-video" />
      <canvas ref={canvasRef} className="hidden-canvas" />
    </div>
  );
}
