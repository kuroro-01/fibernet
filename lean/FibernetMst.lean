structure WEdge where
  u : Nat
  v : Nat
  w : Nat
  deriving Repr, DecidableEq

structure DsuState where
  n : Nat
  parent : Array Nat
  size : Array Nat
  components : Nat

def unionDecreasesComponents (before after : DsuState) (merged : Bool) : Prop :=
  merged = true → after.components + 1 = before.components

structure SpanningTreeSpec (n : Nat) (edges : List WEdge) : Prop where
  edgeCountEq : edges.length = n - 1
  nonEmptyWhenConnected : n > 0 → edges.length = n - 1

def sameTotalWeight (kruskalEdges primEdges : List WEdge) : Prop :=
  (kruskalEdges.map (fun e => e.w)).sum = (primEdges.map (fun e => e.w)).sum

def sampleKruskal : List WEdge := [⟨0, 1, 10⟩, ⟨1, 2, 20⟩]
def samplePrim    : List WEdge := [⟨0, 1, 10⟩, ⟨1, 2, 20⟩]

theorem sample_same_weight : sameTotalWeight sampleKruskal samplePrim := by
  unfold sameTotalWeight
  decide

theorem sample_edge_count : sampleKruskal.length = 3 - 1 := by
  decide
