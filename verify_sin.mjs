// Third, independent exhaustive check of the EPFL "sin" candidate (Node.js >= 18, no dependencies).
//
//   node verify_sin.mjs sin_depth9.blif.gz reference/sin.aig reference/sin.blif
//
// It shares no code with exsim.c or verify_sin.py. The candidate is compared, on all 2^24 inputs
// and all 25 outputs, with BOTH upstream representations of the benchmark: the binary AIGER file
// (simulated by a dedicated AIG simulator) and the reference BLIF (simulated by the generic LUT
// evaluator). A final negative control removes one minterm from one leaf LUT of the candidate and
// requires the comparison to report differences.
//
// Layout: the 24 inputs are split into 12 low bits (4096 patterns = 128 words of 32 bits) and
// 12 high bits (4096 "prefixes"). Nodes that depend only on low inputs are evaluated once. All
// other nodes are evaluated once per prefix; a value is "constant 0", "constant 1" or a
// 4096-bit vector, so logic that is switched off for a prefix costs almost nothing.
import fs from 'node:fs';
import zlib from 'node:zlib';
import crypto from 'node:crypto';

const NPI = 24, NPO = 25, LOW = 12, W = 128, NPREF = 1 << (NPI - LOW);

function load(path) {
  const raw = fs.readFileSync(path);
  return path.endsWith('.gz') ? zlib.gunzipSync(raw) : raw;
}

function popcount(x) {
  x = x - ((x >>> 1) & 0x55555555);
  x = (x & 0x33333333) + ((x >>> 2) & 0x33333333);
  return (((x + (x >>> 4)) & 0x0f0f0f0f) * 0x01010101) >>> 24;
}

// ---------------------------------------------------------------- BLIF
function parseBlif(buf, label) {
  const text = buf.toString('latin1');
  const ids = new Map(), names = [];
  for (let i = 0; i < NPI; i++) { ids.set(`a[${i}]`, i); names.push(`a[${i}]`); }
  const getId = (s) => {
    let v = ids.get(s);
    if (v === undefined) { v = names.length; ids.set(s, v); names.push(s); }
    return v;
  };
  const fanStart = [], fanCnt = [], cubeStart = [], cubeCnt = [], off = [], defined = [];
  const fan = [], cubeCare = [], cubeVal = [];
  let model = false, ended = false, inputs = null, outputs = null;
  let cur = -1, curK = 0, curPol = -1, pending = '', pos = 0;
  const len = text.length;
  while (pos < len) {
    let e = text.indexOf('\n', pos);
    if (e < 0) e = len;
    let line = text.slice(pos, e);
    pos = e + 1;
    const h = line.indexOf('#');
    if (h >= 0) line = line.slice(0, h);
    line = line.trim();
    if (line.endsWith('\\')) { pending += line.slice(0, -1) + ' '; continue; }
    if (pending) { line = pending + line; pending = ''; }
    if (!line) continue;
    if (ended) throw new Error(`${label}: data after .end`);
    if (line.charCodeAt(0) === 46) {
      const t = line.split(/\s+/);
      cur = -1;
      if (t[0] === '.model' && !model) model = true;
      else if (t[0] === '.inputs' && !inputs) inputs = t.slice(1);
      else if (t[0] === '.outputs' && !outputs) outputs = t.slice(1);
      else if (t[0] === '.names' && t.length >= 2) {
        const k = t.length - 2;
        if (k > 16) throw new Error(`${label}: more than 16 fan-ins at ${t[t.length - 1]}`);
        const fs0 = fan.length;
        for (let i = 1; i <= k; i++) fan.push(getId(t[i]));
        const d = getId(t[t.length - 1]);
        if (d < NPI) throw new Error(`${label}: a primary input is driven`);
        if (defined[d]) throw new Error(`${label}: ${t[t.length - 1]} is driven twice`);
        defined[d] = 1; fanStart[d] = fs0; fanCnt[d] = k;
        cubeStart[d] = cubeCare.length; cubeCnt[d] = 0; off[d] = 0;
        cur = d; curK = k; curPol = -1;
      } else if (t[0] === '.end' && t.length === 1) ended = true;
      else throw new Error(`${label}: unsupported or repeated directive ${t[0]}`);
    } else {
      if (cur < 0) throw new Error(`${label}: cover row outside .names`);
      let care = 0, val = 0, outCh;
      if (curK === 0) {
        if (line.length !== 1) throw new Error(`${label}: bad constant row`);
        outCh = line.charCodeAt(0);
      } else {
        for (let i = 0; i < curK; i++) {
          const c = line.charCodeAt(i);
          if (c === 49) { care |= 1 << i; val |= 1 << i; }
          else if (c === 48) care |= 1 << i;
          else if (c !== 45) throw new Error(`${label}: bad pattern at ${names[cur]}`);
        }
        const sep = line.charCodeAt(curK);
        const rest = line.slice(curK).trim();
        if ((sep !== 32 && sep !== 9) || rest.length !== 1) throw new Error(`${label}: bad row at ${names[cur]}`);
        outCh = rest.charCodeAt(0);
      }
      const pol = outCh === 49 ? 1 : outCh === 48 ? 0 : -1;
      if (pol < 0) throw new Error(`${label}: bad output value at ${names[cur]}`);
      if (curPol === -1) { curPol = pol; off[cur] = pol ? 0 : 1; }
      else if (curPol !== pol) throw new Error(`${label}: mixed cover at ${names[cur]}`);
      cubeCare.push(care); cubeVal.push(val); cubeCnt[cur]++;
    }
  }
  if (!model || !ended || !inputs || !outputs) throw new Error(`${label}: incomplete model`);
  const n = names.length;
  const wantIn = new Set(Array.from({ length: NPI }, (_, i) => `a[${i}]`));
  if (inputs.length !== NPI || !inputs.every((s) => wantIn.has(s)) || new Set(inputs).size !== NPI)
    throw new Error(`${label}: unexpected .inputs`);
  const wantOut = Array.from({ length: NPO }, (_, i) => `sin[${i}]`);
  if (outputs.length !== NPO || new Set(outputs).size !== NPO || !wantOut.every((s) => outputs.includes(s)))
    throw new Error(`${label}: unexpected .outputs`);
  for (let v = NPI; v < n; v++) if (!defined[v]) throw new Error(`${label}: ${names[v]} has no driver`);
  const outIds = wantOut.map((s) => ids.get(s));

  // topological order (explicit-stack DFS; state 1 = on the stack)
  const state = new Uint8Array(n).fill(2, 0, NPI);
  const order = new Int32Array(n - NPI);
  let no = 0;
  const stN = [], stI = [];
  for (let r = NPI; r < n; r++) {
    if (state[r]) continue;
    state[r] = 1; stN.push(r); stI.push(0);
    while (stN.length) {
      const top = stN.length - 1, v = stN[top], fs0 = fanStart[v], fc = fanCnt[v];
      let i = stI[top], pushed = false;
      while (i < fc) {
        const u = fan[fs0 + i++];
        if (state[u] === 0) { stI[top] = i; state[u] = 1; stN.push(u); stI.push(0); pushed = true; break; }
        if (state[u] === 1) throw new Error(`${label}: combinational loop at ${names[u]}`);
      }
      if (!pushed) { state[v] = 2; order[no++] = v; stN.pop(); stI.pop(); }
    }
  }

  // statistics: levels, fan-in histogram, nodes outside every output cone
  const level = new Int32Array(n), fanHist = new Array(17).fill(0);
  for (const v of order) {
    let m = -1;
    for (let i = 0; i < fanCnt[v]; i++) m = Math.max(m, level[fan[fanStart[v] + i]]);
    level[v] = m + 1;
    fanHist[fanCnt[v]]++;
  }
  const mark = new Uint8Array(n);
  for (const o of outIds) mark[o] = 1;
  let dangling = 0;
  for (let k = order.length - 1; k >= 0; k--) {
    const v = order[k];
    if (!mark[v]) { dangling++; continue; }
    for (let i = 0; i < fanCnt[v]; i++) mark[fan[fanStart[v] + i]] = 1;
  }
  return {
    label, n, names, order, outIds, level, fanHist, dangling,
    fanStart: Int32Array.from(fanStart), fanCnt: Uint8Array.from(fanCnt), fan: Int32Array.from(fan),
    cubeStart: Int32Array.from(cubeStart), cubeCnt: Int32Array.from(cubeCnt),
    cubeCare: Uint16Array.from(cubeCare), cubeVal: Uint16Array.from(cubeVal), off: Uint8Array.from(off),
  };
}

function lowPattern(V, base, i) {
  const pat = [0xaaaaaaaa, 0xcccccccc, 0xf0f0f0f0, 0xff00ff00, 0xffff0000];
  for (let w = 0; w < W; w++) V[base + w] = i < 5 ? pat[i] : ((w >> (i - 5)) & 1 ? 0xffffffff : 0);
}

// ---------------------------------------------------------------- generic LUT evaluator
function makeEvaluator(net) {
  const { n, order, fanStart, fanCnt, fan, cubeStart, cubeCnt, cubeCare, cubeVal, off, outIds } = net;
  const isHigh = new Uint8Array(n);
  for (let i = LOW; i < NPI; i++) isHigh[i] = 1;
  for (const v of order) {
    let h = 0;
    for (let i = 0; i < fanCnt[v]; i++) h |= isHigh[fan[fanStart[v] + i]];
    isHigh[v] = h;
  }
  const slot = new Int32Array(n).fill(-1);
  let ns = 0;
  for (let i = 0; i < LOW; i++) slot[i] = ns++;
  const lowNodes = [], highNodes = [];
  for (const v of order) if (!isHigh[v]) { slot[v] = ns++; lowNodes.push(v); }
  for (const v of order) if (isHigh[v]) { slot[v] = ns++; highNodes.push(v); }
  const V = new Uint32Array(ns * W);
  const kind = new Uint8Array(n);            // 0 / 1 = constant, 2 = vector stored at slot
  for (let i = 0; i < LOW; i++) { lowPattern(V, i * W, i); kind[i] = 2; }
  const vOff = new Int32Array(16), vInv = new Int32Array(16), tmp = new Int32Array(W);

  function evalNode(v) {
    const base = slot[v] * W, fs0 = fanStart[v], fc = fanCnt[v];
    let acc = 0;
    for (let c = cubeStart[v], ce = c + cubeCnt[v]; c < ce; c++) {
      const care = cubeCare[c], val = cubeVal[c];
      let nv = 0, zero = false;
      for (let i = 0; i < fc; i++) {
        if (!((care >> i) & 1)) continue;
        const f = fan[fs0 + i], want = (val >> i) & 1, k = kind[f];
        if (k === 2) { vOff[nv] = slot[f] * W; vInv[nv] = want ? 0 : -1; nv++; }
        else if (k !== want) { zero = true; break; }
      }
      if (zero) continue;
      if (nv === 0) { acc = 1; break; }
      if (acc === 0) {
        let o = vOff[0], m = vInv[0];
        for (let w = 0; w < W; w++) V[base + w] = V[o + w] ^ m;
        for (let j = 1; j < nv; j++) {
          o = vOff[j]; m = vInv[j];
          for (let w = 0; w < W; w++) V[base + w] &= V[o + w] ^ m;
        }
        acc = 2;
      } else {
        let o = vOff[0], m = vInv[0];
        for (let w = 0; w < W; w++) tmp[w] = V[o + w] ^ m;
        for (let j = 1; j < nv; j++) {
          o = vOff[j]; m = vInv[j];
          for (let w = 0; w < W; w++) tmp[w] &= V[o + w] ^ m;
        }
        for (let w = 0; w < W; w++) V[base + w] |= tmp[w];
      }
    }
    if (off[v]) {
      if (acc === 2) for (let w = 0; w < W; w++) V[base + w] = ~V[base + w];
      else acc ^= 1;
    }
    if (acc === 2) {                          // a vector that is constant becomes a constant
      const first = V[base];
      if (first === 0 || first === 0xffffffff) {
        let w = 1;
        while (w < W && V[base + w] === first) w++;
        if (w === W) acc = first ? 1 : 0;
      }
    }
    kind[v] = acc;
  }

  function evalLow() {
    for (const v of lowNodes) {
      evalNode(v);
      if (kind[v] !== 2) { V.fill(kind[v] ? 0xffffffff : 0, slot[v] * W, slot[v] * W + W); kind[v] = 2; }
    }
  }
  evalLow();

  const hn = Int32Array.from(highNodes);
  function evalPrefix(P) {
    for (let i = LOW; i < NPI; i++) kind[i] = (P >> (i - LOW)) & 1;
    for (let k = 0; k < hn.length; k++) evalNode(hn[k]);
  }
  function output(o, dst, at) {
    const v = outIds[o], k = kind[v];
    if (k === 2) { const b = slot[v] * W; for (let w = 0; w < W; w++) dst[at + w] = V[b + w]; }
    else dst.fill(k ? 0xffffffff : 0, at, at + W);
  }
  return { evalLow, evalPrefix, output, lowNodes, highNodes };
}

// ---------------------------------------------------------------- binary AIGER
function parseAig(buf) {
  let p = buf.indexOf(10);
  const hdr = buf.toString('latin1', 0, p).split(' ');
  const [M, I, L, O, A] = hdr.slice(1, 6).map(Number);
  if (hdr[0] !== 'aig' || I !== NPI || L !== 0 || O !== NPO || M !== I + A) throw new Error('unexpected AIGER header');
  p++;
  const outs = [];
  for (let o = 0; o < O; o++) { const e = buf.indexOf(10, p); outs.push(Number(buf.toString('latin1', p, e))); p = e + 1; }
  const r0 = new Int32Array(A), r1 = new Int32Array(A);
  const rd = () => { let x = 0, s = 0; for (;;) { const b = buf[p++]; x |= (b & 0x7f) << s; if (!(b & 0x80)) return x; s += 7; } };
  for (let i = 0; i < A; i++) {
    const lhs = 2 * (I + 1 + i), a = lhs - rd(), b = a - rd();
    if (a >= lhs || b > a || b < 0) throw new Error('malformed AIGER and-gate');
    r0[i] = a; r1[i] = b;
  }
  const inIdx = Array.from({ length: I }, (_, k) => k), outIdx = Array.from({ length: O }, (_, k) => k);
  let symbols = 0;
  for (const s of buf.toString('latin1', p).split('\n')) {
    if (s === 'c') break;
    const m = /^([io])(\d+) (?:a|sin)\[(\d+)\]$/.exec(s);
    if (!m) { if (s) throw new Error('unexpected AIGER symbol: ' + s); continue; }
    (m[1] === 'i' ? inIdx : outIdx)[Number(m[2])] = Number(m[3]);
    symbols++;
  }
  return { M, I, O, A, outs, r0, r1, inIdx, outIdx, symbols };
}

function makeAigSim(aig) {
  const { M, I, A, outs, r0, r1, inIdx, outIdx } = aig;
  const X = new Int32Array((M + 1) * W);
  for (let k = 0; k < I; k++) if (inIdx[k] < LOW) lowPattern(X, (k + 1) * W, inIdx[k]);
  function evalPrefix(P) {
    for (let k = 0; k < I; k++) {
      const a = inIdx[k];
      if (a >= LOW) X.fill((P >> (a - LOW)) & 1 ? -1 : 0, (k + 1) * W, (k + 2) * W);
    }
    for (let i = 0; i < A; i++) {
      const a = r0[i], b = r1[i], ao = (a >> 1) * W, bo = (b >> 1) * W, am = -(a & 1), bm = -(b & 1), o = (I + 1 + i) * W;
      for (let w = 0; w < W; w++) X[o + w] = (X[ao + w] ^ am) & (X[bo + w] ^ bm);
    }
  }
  function output(o, dst, at) {               // o = index of sin[o]
    const lit = outs[outIdx.indexOf(o)], b = (lit >> 1) * W, m = -(lit & 1);
    for (let w = 0; w < W; w++) dst[at + w] = X[b + w] ^ m;
  }
  return { evalPrefix, output };
}

// ---------------------------------------------------------------- main
const [candPath, aigPath, blifPath] = process.argv.slice(2);
if (!candPath || !aigPath || !blifPath) {
  console.error('usage: node verify_sin.mjs CANDIDATE.blif[.gz] reference/sin.aig reference/sin.blif');
  process.exit(2);
}
const t0 = Date.now();
const candBuf = load(candPath);
console.log('Candidate SHA-256 (uncompressed):', crypto.createHash('sha256').update(candBuf).digest('hex'));
const cand = parseBlif(candBuf, 'candidate');
const nodes = cand.n - NPI;
const maxFan = cand.fanHist.reduce((m, c, k) => (c ? k : m), 0);
const outLevels = cand.outIds.map((v) => cand.level[v]);
const depth = Math.max(...outLevels);
const hist = {};
for (const l of outLevels) hist[l] = (hist[l] || 0) + 1;
console.log(`LUTs: ${nodes}  maximum fan-in: ${maxFan}  depth: ${depth}`);
console.log('Fan-in histogram:', cand.fanHist.map((c, k) => (c ? `${k}:${c}` : '')).filter(Boolean).join(' '));
console.log('Output depths (level:count):', JSON.stringify(hist), ' LUTs outside every output cone:', cand.dangling);

const ref = parseBlif(load(blifPath), 'reference BLIF');
const aig = parseAig(load(aigPath));
console.log(`Reference BLIF: ${ref.n - NPI} nodes.  Reference AIG: ${aig.A} AND gates, ${aig.symbols} symbols.`);

const ce = makeEvaluator(cand), re = makeEvaluator(ref), as = makeAigSim(aig);
console.log(`Candidate nodes on low inputs only: ${ce.lowNodes.length}, per-prefix nodes: ${ce.highNodes.length}`);

const cache = new Uint32Array(NPO * NPREF * W);       // AIG outputs, reused by the negative control
const c = new Uint32Array(W), b = new Uint32Array(W);
let misAig = 0, misBlif = 0, refDisagree = 0, first = null;
const ones = new Array(NPO).fill(0);
for (let P = 0; P < NPREF; P++) {
  ce.evalPrefix(P); re.evalPrefix(P); as.evalPrefix(P);
  for (let o = 0; o < NPO; o++) {
    const at = (o * NPREF + P) * W;
    ce.output(o, c, 0); re.output(o, b, 0); as.output(o, cache, at);
    for (let w = 0; w < W; w++) {
      const d = c[w] ^ cache[at + w];
      if (d) {
        misAig += popcount(d);
        if (!first) first = { input: P * 4096 + w * 32 + (31 - Math.clz32(d & -d)), output: `sin[${o}]` };
      }
      const d2 = c[w] ^ b[w];
      if (d2) misBlif += popcount(d2);
      const d3 = b[w] ^ cache[at + w];
      if (d3) refDisagree += popcount(d3);
      ones[o] += popcount(c[w]);
    }
  }
  if ((P & 511) === 511) console.error(`  ${P + 1}/${NPREF} prefixes, ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}
console.log(`Inputs: ${NPREF * 4096}  outputs: ${NPO}  compared bits: ${NPREF * 4096 * NPO}`);
console.log('Ones per candidate output:', ones.join(' '));
console.log('Mismatching bits, candidate vs reference AIG :', misAig);
console.log('Mismatching bits, candidate vs reference BLIF:', misBlif);
console.log('Mismatching bits, reference AIG vs reference BLIF:', refDisagree);
if (first) console.log('First counterexample:', JSON.stringify(first));

// Negative control: delete one minterm from one six-input leaf LUT written as disjoint minterms.
const leaves = ce.lowNodes.filter((v) => {
  if (cand.fanCnt[v] !== 6 || cand.cubeCnt[v] < 2 || cand.level[v] !== 1) return false;
  for (let q = 0; q < cand.cubeCnt[v]; q++) if (cand.cubeCare[cand.cubeStart[v] + q] !== 63) return false;
  return true;
});
const victim = leaves.length ? leaves[leaves.length >> 1] : -1;
let control = -1;
if (victim >= 0) {
  cand.cubeCnt[victim]--;
  ce.evalLow();
  control = 0;
  for (let P = 0; P < NPREF; P++) {
    ce.evalPrefix(P);
    for (let o = 0; o < NPO; o++) {
      const at = (o * NPREF + P) * W;
      ce.output(o, c, 0);
      for (let w = 0; w < W; w++) { const d = c[w] ^ cache[at + w]; if (d) control += popcount(d); }
    }
  }
  cand.cubeCnt[victim]++;
  console.log(`Negative control (one minterm removed from ${cand.names[victim]}): ${control} mismatching bits`);
} else console.log('Negative control: no suitable leaf LUT found');

const ok = misAig === 0 && misBlif === 0 && refDisagree === 0 && control > 0 && maxFan <= 6;
console.log(ok ? `RESULT: EQUIVALENT on all 2^24 inputs; ${nodes} LUTs, depth ${depth}; negative control detected.`
               : 'RESULT: CHECK FAILED');
console.log(`Time: ${((Date.now() - t0) / 1000).toFixed(0)} s`);
process.exit(ok ? 0 : 1);
