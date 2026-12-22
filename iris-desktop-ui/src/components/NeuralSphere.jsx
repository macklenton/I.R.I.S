
import { useEffect, useRef } from "react";

const STATUS_CONFIG = {
  idle: {
    label: "STANDBY",
    color: "#00D9FF",
    glow: "rgba(0, 217, 255, 0.18)",
    speed: 0.002,
    pulse: 0.08,
    ringSpeed: 0.003,
  },
  listening: {
    label: "LISTENING",
    color: "#38BDF8",
    glow: "rgba(56, 189, 248, 0.28)",
    speed: 0.009,
    pulse: 0.2,
    ringSpeed: 0.009,
  },
  thinking: {
    label: "PROCESSING",
    color: "#818CF8",
    glow: "rgba(99, 102, 241, 0.28)",
    speed: 0.014,
    pulse: 0.25,
    ringSpeed: 0.015,
  },
  speaking: {
    label: "SPEAKING",
    color: "#22D3EE",
    glow: "rgba(34, 211, 238, 0.3)",
    speed: 0.012,
    pulse: 0.3,
    ringSpeed: 0.012,
  },
};

function NeuralSphere({ status = "idle" }) {
  const canvasRef = useRef(null);
  const statusRef = useRef(status);

  useEffect(() => {
    statusRef.current = status;
  }, [status]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let animationFrame;
    let width = 0;
    let height = 0;
    let rotation = 0;
    let ringRotation = 0;
    let lastFrame = 0;

    const FPS_INTERVAL = 1000 / 30;
    const NODE_COUNT = 110;

    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    );

    const nodes = Array.from({ length: NODE_COUNT }, (_, index) => {
      const y = 1 - (index / (NODE_COUNT - 1)) * 2;
      const radius = Math.sqrt(1 - y * y);
      const angle = Math.PI * (3 - Math.sqrt(5)) * index;

      return {
        x: Math.cos(angle) * radius,
        y,
        z: Math.sin(angle) * radius,
        phase: Math.random() * Math.PI * 2,
      };
    });

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);

      width = rect.width;
      height = rect.height;

      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const drawRing = (
      centerX,
      centerY,
      radius,
      rotationAngle,
      color,
      alpha,
      lineWidth = 1
    ) => {
      ctx.save();
      ctx.translate(centerX, centerY);
      ctx.rotate(rotationAngle);

      ctx.beginPath();
      ctx.ellipse(
        0,
        0,
        radius,
        radius * 0.34,
        0,
        0,
        Math.PI * 2
      );

      ctx.strokeStyle = color;
      ctx.globalAlpha = alpha;
      ctx.lineWidth = lineWidth;
      ctx.shadowBlur = 12;
      ctx.shadowColor = color;
      ctx.stroke();

      ctx.restore();
      ctx.globalAlpha = 1;
      ctx.shadowBlur = 0;
    };

    const draw = (timestamp) => {
      animationFrame = requestAnimationFrame(draw);

      if (timestamp - lastFrame < FPS_INTERVAL) return;
      lastFrame = timestamp;

      ctx.clearRect(0, 0, width, height);

      const currentStatus =
        STATUS_CONFIG[statusRef.current] || STATUS_CONFIG.idle;

      const color = currentStatus.color;
      const motionScale = reducedMotion.matches ? 0 : 1;

      rotation += currentStatus.speed * motionScale;
      ringRotation += currentStatus.ringSpeed * motionScale;

      const centerX = width / 2;
      const centerY = height / 2;

      const radius = Math.min(width, height) * 0.32;

      const pulse =
        1 +
        Math.sin(timestamp * 0.002) *
          currentStatus.pulse;

      // Central holographic atmosphere.
      const glow = ctx.createRadialGradient(
        centerX,
        centerY,
        radius * 0.1,
        centerX,
        centerY,
        radius * 1.9
      );

      glow.addColorStop(0, currentStatus.glow);
      glow.addColorStop(0.45, "rgba(30, 100, 180, 0.07)");
      glow.addColorStop(1, "rgba(6, 10, 18, 0)");

      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, width, height);

      // Outer holographic orbital rings.
      drawRing(
        centerX,
        centerY,
        radius * 1.55,
        ringRotation * 0.6,
        color,
        0.24,
        0.8
      );

      drawRing(
        centerX,
        centerY,
        radius * 1.4,
        -ringRotation,
        color,
        0.42,
        1
      );

      drawRing(
        centerX,
        centerY,
        radius * 1.18,
        ringRotation * 1.4,
        color,
        0.3,
        0.8
      );

      // Circular technical markers.
      ctx.save();
      ctx.translate(centerX, centerY);
      ctx.rotate(-ringRotation * 0.8);

      for (let i = 0; i < 48; i++) {
        const angle = (Math.PI * 2 * i) / 48;
        const major = i % 4 === 0;

        const innerRadius = radius * 1.27;
        const outerRadius = innerRadius + (major ? 9 : 4);

        ctx.beginPath();
        ctx.moveTo(
          Math.cos(angle) * innerRadius,
          Math.sin(angle) * innerRadius
        );
        ctx.lineTo(
          Math.cos(angle) * outerRadius,
          Math.sin(angle) * outerRadius
        );

        ctx.strokeStyle = color;
        ctx.globalAlpha = major ? 0.7 : 0.28;
        ctx.lineWidth = major ? 1.3 : 0.7;
        ctx.stroke();
      }

      ctx.restore();
      ctx.globalAlpha = 1;

      // Rotating neural sphere.
      const projected = nodes.map((node) => {
        const x =
          node.x * Math.cos(rotation) -
          node.z * Math.sin(rotation);

        const z =
          node.x * Math.sin(rotation) +
          node.z * Math.cos(rotation);

        const perspective = 2.6 / (2.6 + z * 0.45);

        return {
          x: centerX + x * radius * perspective * pulse,
          y: centerY + node.y * radius * perspective * pulse,
          z,
          depth: (z + 1) / 2,
          phase: node.phase,
        };
      });

      // Connections between nearby neural nodes.
      ctx.lineWidth = 0.7;

      for (let i = 0; i < projected.length; i++) {
        for (let j = i + 1; j < projected.length; j++) {
          const a = projected[i];
          const b = projected[j];

          const dx = a.x - b.x;
          const dy = a.y - b.y;
          const distance = Math.sqrt(dx * dx + dy * dy);

          if (distance < radius * 0.39) {
            const alpha =
              (1 - distance / (radius * 0.39)) *
              0.32 *
              ((a.depth + b.depth) / 2);

            ctx.strokeStyle = color;
            ctx.globalAlpha = alpha;

            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
      }

      ctx.globalAlpha = 1;

      // Neural particles.
      projected.forEach((point) => {
        const particlePulse =
          0.65 +
          Math.sin(timestamp * 0.002 + point.phase) * 0.35;

        const size = 1 + point.depth * 1.8;

        ctx.beginPath();
        ctx.arc(
          point.x,
          point.y,
          size * particlePulse,
          0,
          Math.PI * 2
        );

        ctx.fillStyle = color;
        ctx.globalAlpha = 0.3 + point.depth * 0.7;
        ctx.shadowBlur = 10;
        ctx.shadowColor = color;
        ctx.fill();
      });

      ctx.globalAlpha = 1;
      ctx.shadowBlur = 0;

      // Core illumination.
      const core = ctx.createRadialGradient(
        centerX,
        centerY,
        0,
        centerX,
        centerY,
        radius * 0.55
      );

      core.addColorStop(0, currentStatus.glow);
      core.addColorStop(0.45, "rgba(54, 139, 255, 0.09)");
      core.addColorStop(1, "rgba(0, 217, 255, 0)");

      ctx.fillStyle = core;
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius * 0.55, 0, Math.PI * 2);
      ctx.fill();

      // Small orbital signal points.
      for (let i = 0; i < 4; i++) {
        const angle =
          ringRotation * (i % 2 === 0 ? 1 : -1) +
          (Math.PI * 2 * i) / 4;

        const orbitRadius = radius * 1.4;

        const x = centerX + Math.cos(angle) * orbitRadius;
        const y =
          centerY +
          Math.sin(angle) * orbitRadius * 0.34;

        ctx.beginPath();
        ctx.arc(x, y, i % 2 === 0 ? 2.3 : 1.5, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.shadowBlur = 12;
        ctx.shadowColor = color;
        ctx.fill();
      }

      ctx.shadowBlur = 0;
    };

    resize();

    const observer = new ResizeObserver(resize);
    observer.observe(canvas);

    animationFrame = requestAnimationFrame(draw);

    return () => {
      cancelAnimationFrame(animationFrame);
      observer.disconnect();
    };
  }, []);

  const currentStatus =
    STATUS_CONFIG[status] || STATUS_CONFIG.idle;

  return (
    <div
      className="relative mx-auto h-[300px] w-full max-w-[420px] select-none"
      role="img"
      aria-label={`IRIS artificial intelligence core: ${currentStatus.label}`}
    >
      <canvas
        ref={canvasRef}
        className="h-full w-full"
        aria-hidden="true"
      />

      {/* Central IRIS identity */}
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <div className="flex flex-col items-center">
          <span
            className="font-display text-3xl font-bold tracking-[0.35em] text-white"
            style={{
              textShadow: `0 0 12px ${currentStatus.color}, 0 0 28px ${currentStatus.color}`,
            }}
          >
            IRIS
          </span>

          <span
            className="mt-2 font-mono text-[9px] tracking-[0.32em] transition-colors duration-500"
            style={{ color: currentStatus.color }}
          >
            {currentStatus.label}
          </span>

          <div
            className="mt-3 h-px w-12 transition-colors duration-500"
            style={{
              backgroundColor: currentStatus.color,
              boxShadow: `0 0 12px ${currentStatus.color}`,
            }}
          />

          <span className="mt-2 font-mono text-[7px] tracking-[0.28em] text-slate-500">
            NEURAL INTERFACE
          </span>
        </div>
      </div>
    </div>
  );
}

export default NeuralSphere;
