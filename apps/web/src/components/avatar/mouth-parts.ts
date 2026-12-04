import type { VRM, VRMExpressionMorphTargetBind } from "@pixiv/three-vrm";
import { MathUtils, type Mesh } from "three";
import type { GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";

// Hình cảm xúc há miệng sẵn, cộng dồn với miệng nói. Model VRoid (`AvatarSample_E`) tách mỗi cảm xúc thành morph
// `Fcl_BRW_*`, `Fcl_EYE_*`, `Fcl_MTH_*`, còn expression bind `Fcl_ALL_*` (vùng miệng bằng đúng `MTH`). Nên trừ bớt
// phần `MTH` bằng trọng số âm: mắt và mày giữ nguyên cường độ, chỉ miệng nhẹ đi.
//
// `gap`: độ hở môi của `Fcl_MTH_*` theo đơn vị miệng "a", đo trên file `AvatarSample_E`. `keep`: phần miệng cảm xúc
// giữ lại (chỉnh bằng mắt). `smile`: morph cười khép miệng (`Fcl_MTH_Fun`, độ hở ~0) bù vào phần đã trừ.
const PARTS = [
  { expression: "happy", name: "Joy", gap: 1.52, keep: 0.25, smile: "Fun" },
  { expression: "sad", name: "Sorrow", gap: 0.58, keep: 0.5, smile: null },
  { expression: "Surprised", name: "Surprised", gap: 1.41, keep: 0.5, smile: null },
] as const;
/** Giảm miệng nói theo độ hở còn lại của mặt cảm xúc. */
const SPEECH_OVERLAP = 0.8;

// Model không tách morph như trên: chỉ co giãn miệng nói. Hai hệ số đo trên `Mocking_Spit_Strawberry`
// (joy cùng chiều miệng "a", sorrow ngược chiều); không đúng cho model khác.
const FALLBACK_JOY = 0.6;
const FALLBACK_SORROW = 0.8;

/** Tên morph chỉ nằm ở `extras` của primitive nên `GLTFLoader` không đưa vào `morphTargetDictionary`. */
function morphNames(gltf: GLTF, suffix: string): string[] | undefined {
  const meshes = (gltf.parser.json as { meshes?: { primitives: { extras?: { targetNames?: string[] } }[] }[] }).meshes;
  return meshes?.map((m) => m.primitives[0]?.extras?.targetNames).find((n) => n?.some((x) => x.endsWith(suffix)));
}

function findParts(gltf: GLTF, vrm: VRM) {
  return PARTS.flatMap((part) => {
    const bind = vrm.expressionManager?.getExpression(part.expression)?.binds[0] as VRMExpressionMorphTargetBind | undefined;
    const names = morphNames(gltf, `Fcl_ALL_${part.name}`);
    if (!bind || !names?.[bind.index]?.endsWith(`Fcl_ALL_${part.name}`)) return [];
    const indexOf = (name: string) => names.findIndex((x) => x.endsWith(`Fcl_MTH_${name}`));
    const mouth = indexOf(part.name);
    const smile = part.smile ? indexOf(part.smile) : -1;
    return mouth < 0 ? [] : [{ ...part, meshes: bind.primitives as Mesh[], mouth, smileIndex: smile }];
  });
}

/**
 * Trả về hàm gọi sau khi đã đặt trọng số cảm xúc: chỉnh phần miệng của mặt cảm xúc và trả về hệ số nhân cho độ mở
 * của miệng nói.
 */
export function createMouthBlend(gltf: GLTF, vrm: VRM): () => number {
  const parts = findParts(gltf, vrm);
  const weight = (name: string) => vrm.expressionManager?.getValue(name) ?? 0;
  if (!parts.length) {
    return () => MathUtils.clamp(1 - FALLBACK_JOY * weight("happy") + FALLBACK_SORROW * weight("sad"), 0.3, 1.8);
  }
  return () => {
    let open = 0;
    for (const p of parts) {
      const w = weight(p.expression);
      const removed = w * (1 - p.keep);
      for (const mesh of p.meshes) {
        const influences = mesh.morphTargetInfluences;
        if (!influences) continue;
        influences[p.mouth] = -removed;
        if (p.smileIndex >= 0) influences[p.smileIndex] = removed;
      }
      open += p.gap * p.keep * w;
    }
    return MathUtils.clamp(1 - SPEECH_OVERLAP * open, 0.5, 1);
  };
}
