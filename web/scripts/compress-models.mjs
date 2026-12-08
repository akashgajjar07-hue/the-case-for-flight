// Meshopt-compress the Blender exports and check that every mesh still has normals and UVs.
// node scripts/compress-models.mjs <raw_dir> <out_dir>
import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, prune, meshopt } from "@gltf-transform/functions";
import { MeshoptEncoder, MeshoptDecoder } from "meshoptimizer";
import { readdirSync, statSync, mkdirSync } from "node:fs";
import { join } from "node:path";

const [raw, out] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder });

for (const file of readdirSync(raw).filter((f) => f.endsWith(".glb"))) {
  const doc = await io.read(join(raw, file));
  // keepLeaves/keepExtras: semantic empties and their explode offsets must survive
  await doc.transform(dedup(), prune({ keepLeaves: true, keepExtras: true, keepAttributes: true }),
    meshopt({ encoder: MeshoptEncoder, level: "medium" }));
  await io.write(join(out, file), doc);
  const check = await io.read(join(out, file));
  let triangles = 0, primitives = 0;
  for (const mesh of check.getRoot().listMeshes()) for (const p of mesh.listPrimitives()) {
    primitives++;
    if (!p.getAttribute("NORMAL") || !p.getAttribute("TEXCOORD_0")) throw new Error(`${file}: missing normals or UVs`);
    triangles += (p.getIndices()?.getCount() ?? p.getAttribute("POSITION").getCount()) / 3;
  }
  const semantic = check.getRoot().listNodes().filter((n) => n.getExtras().semantic_id).length;
  console.log(file, `${(statSync(join(raw, file)).size / 1e6).toFixed(2)} MB -> ${(statSync(join(out, file)).size / 1e6).toFixed(2)} MB`,
    `${Math.round(triangles)} triangles, ${primitives} draw calls, ${semantic} semantic nodes`);
}
