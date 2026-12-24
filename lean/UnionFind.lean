/-!
Hợp–tìm (union–find) viết bằng Lean 4 lõi, bám theo `src/fibernet/dsu.py`, và chứng minh tính đúng.

* `union_same`       : `union a b` gộp đúng hai lớp của `a`, `b` và giữ nguyên các lớp khác.
* `find_spec`        : `find` trả về gốc của lớp; nén đường đi không đổi lớp nào.
* `kruskal_connected`: sau khi xử lý một danh sách cạnh, cùng lớp ⇔ nối được bằng các cạnh đó.
* `union_components`, `kruskal_forest`: số lớp giảm đúng 1; cạnh được chọn không khép chu trình.
-/

namespace FiberNet

variable {n : Nat}

/-! ## Hai bổ đề đếm -/

theorem countP_lt_of {α : Type} (p q : α → Bool) (l : List α) (hpq : ∀ y ∈ l, p y → q y)
    (c : α) (hc : c ∈ l) (hp : p c = false) (hq : q c = true) : l.countP p < l.countP q := by
  induction l with
  | nil => simp at hc
  | cons a l ih =>
    have htail : ∀ y ∈ l, p y → q y := fun y hy => hpq y (List.mem_cons_of_mem _ hy)
    have hle : l.countP p ≤ l.countP q := List.countP_mono_left htail
    rw [List.countP_cons, List.countP_cons]
    rcases List.mem_cons.mp hc with rfl | h
    · simp [hp, hq]; omega
    · have := ih htail h
      cases hpa : p a
      · simp; omega
      · simp [hpq a (List.mem_cons_self ..) hpa]; omega

/-- Đổi đúng một phần tử từ "đúng" sang "sai" thì số đếm giảm đúng 1. -/
theorem countP_flip {α : Type} (p q : α → Bool) (l : List α) (hl : l.Nodup)
    (c : α) (hc : c ∈ l) (hp : p c = true) (hq : q c = false) (h : ∀ y, y ≠ c → p y = q y) :
    l.countP q + 1 = l.countP p := by
  induction l with
  | nil => simp at hc
  | cons a l ih =>
    rw [List.nodup_cons] at hl
    rw [List.countP_cons, List.countP_cons]
    by_cases hac : a = c
    · subst hac
      have : l.countP p = l.countP q := List.countP_congr fun y hy => by
        rw [h y (fun e => hl.1 (e ▸ hy))]
      simp [hp, hq, this]
    · have := ih hl.2 ((List.mem_cons.mp hc).resolve_left (Ne.symm hac))
      rw [h a hac]; omega

theorem get_set {α : Type} (v : Vector α n) (c x : Fin n) (a : α) :
    (v.set c.val a c.isLt)[x] = if x = c then a else v[x] := by
  simp only [Fin.getElem_fin, Vector.getElem_set, Fin.val_inj, eq_comm]

/-! ## Trạng thái hợp lệ -/

/-- Số đỉnh có `size` lớn hơn `size[x]`: độ đo giảm thật sự mỗi lần đi lên cha. -/
def above (size : Vector Nat n) (x : Fin n) : Nat :=
  (List.finRange n).countP (fun y => size[x] < size[y])

theorem above_lt (size : Vector Nat n) (x y : Fin n) (h : size[x] < size[y]) :
    above size y < above size x :=
  countP_lt_of _ _ _ (fun z _ hz => by simp only [decide_eq_true_eq] at hz ⊢; omega)
    y (List.mem_finRange y) (by simp) (decide_eq_true h)

/-- Số gốc, tức là số lớp. -/
def numRoots (parent : Vector (Fin n) n) : Nat :=
  (List.finRange n).countP (fun x => parent[x] = x)

/-- Ba mảng như trong Python, kèm bất biến. Mọi giá trị kiểu `DSU n` đều hợp lệ. -/
structure DSU (n : Nat) where
  parent : Vector (Fin n) n
  size : Vector Nat n
  components : Nat
  size_pos : ∀ x : Fin n, 0 < size[x]
  /-- Cha (khác chính nó) luôn có `size` lớn hơn con, nên không có chu trình. -/
  size_lt : ∀ x : Fin n, parent[x] ≠ x → size[x] < size[parent[x]]
  count : components = numRoots parent

namespace DSU

/-- `parent[x]` viết dạng hàm, để `rw` thay được `x` (chỉ số mảng mang theo chứng minh). -/
abbrev par (s : DSU n) (x : Fin n) : Fin n := s.parent[x]

/-- Trạng thái ban đầu: mỗi đỉnh một lớp. -/
def init (n : Nat) : DSU n where
  parent := Vector.ofFn id
  size := Vector.replicate n 1
  components := n
  size_pos x := by simp
  size_lt x h := by simp at h
  count := by
    unfold numRoots
    rw [List.countP_eq_length.mpr (fun x _ => by simp), List.length_finRange]

/-- Đi lên cha tới khi gặp gốc. Hàm toàn phần: `above` giảm sau mỗi bước. -/
def root (s : DSU n) (x : Fin n) : Fin n :=
  if _h : s.par x = x then x else root s (s.par x)
termination_by above s.size x
decreasing_by exact above_lt _ _ _ (s.size_lt x _h)

/-- Hai đỉnh cùng lớp: đi lên cùng một gốc. -/
def Same (s : DSU n) (x y : Fin n) : Prop := s.root x = s.root y

theorem root_of_isRoot (s : DSU n) (x : Fin n) (h : s.par x = x) : s.root x = x := by
  rw [root.eq_def s x, dite_eq_left h]

theorem root_step (s : DSU n) (x : Fin n) (h : s.par x ≠ x) :
    s.root x = s.root (s.par x) := by
  rw [root.eq_def s x, dite_eq_right h]

theorem parent_root (s : DSU n) (x : Fin n) : s.par (s.root x) = s.root x := by
  fun_induction root s x with
  | case1 x h => exact h
  | case2 x h ih => exact ih

theorem root_root (s : DSU n) (x : Fin n) : s.root (s.root x) = s.root x :=
  root_of_isRoot _ _ (parent_root _ _)

theorem isRoot_of_root_eq (s : DSU n) (x : Fin n) (h : s.root x = x) : s.par x = x := by
  have := parent_root s x
  simp only [h] at this
  exact this

theorem size_lt_root (s : DSU n) (x : Fin n) (h : s.par x ≠ x) :
    s.size[x] < s.size[(s.root x)] := by
  fun_induction root s x with
  | case1 x hx => exact absurd hx h
  | case2 x hx ih =>
    simp only [root_step s x hx]
    have h1 := s.size_lt x hx
    by_cases h2 : s.par (s.par x) = s.par x
    · simp only [root_of_isRoot _ _ h2]; exact h1
    · exact Nat.lt_trans h1 (ih h2)

/-! ## `find` và nén đường đi -/

/-- Phép gán `parent[c] = r` của vòng lặp nén đường đi. -/
def setParent (s : DSU n) (c r : Fin n) (hc : s.par c ≠ c) (h : s.size[c] < s.size[r]) :
    DSU n where
  parent := s.parent.set c.val r c.isLt
  size := s.size
  components := s.components
  size_pos := s.size_pos
  size_lt x hx := by
    simp only [get_set] at hx ⊢
    split
    · next e => simp only [e]; exact h
    · next e => rw [ite_eq_right e] at hx; exact s.size_lt x hx
  count := by
    rw [s.count]
    refine List.countP_congr fun x _ => ?_
    simp only [decide_eq_true_eq, get_set]
    split
    · next e =>
      subst e
      have : r ≠ x := by intro hr; rw [hr] at h; omega
      exact iff_of_false hc this
    · exact Iff.rfl

/-- Nối thẳng một đỉnh vào gốc của nó không đổi gốc của đỉnh nào. -/
theorem root_setParent (s : DSU n) (c r : Fin n) (hc : s.par c ≠ c)
    (h : s.size[c] < s.size[r]) (hr : s.root c = r) (y : Fin n) :
    (s.setParent c r hc h).root y = s.root y := by
  have hget : ∀ z, (s.setParent c r hc h).par z = if z = c then r else s.par z :=
    fun z => get_set _ _ _ _
  have hrc : r ≠ c := by intro e; rw [e] at h; omega
  fun_induction root s y with
  | case1 y hy =>
    have hyc : y ≠ c := fun e => hc (e ▸ hy)
    exact root_of_isRoot _ _ (by rw [hget, ite_eq_right hyc]; exact hy)
  | case2 y hy ih =>
    by_cases hyc : y = c
    · subst hyc
      have hnew : (s.setParent y r hc h).par y = r := by rw [hget, ite_eq_left rfl]
      have hroot : (s.setParent y r hc h).par r = r := by
        rw [hget, ite_eq_right hrc, ← hr]; exact parent_root _ _
      rw [root_step _ y (by rw [hnew]; exact hrc), hnew, root_of_isRoot _ _ hroot,
        ← root_step s y hy, hr]
    · have hnew : (s.setParent c r hc h).par y = s.par y := by rw [hget, ite_eq_right hyc]
      rw [root_step _ y (by rw [hnew]; exact hy), hnew, ih]

/-- Vòng lặp thứ hai của `find`: trỏ mọi đỉnh trên đường từ `curr` về gốc `r`. -/
def compress (s : DSU n) (r curr : Fin n) (h : s.root curr = r) : DSU n :=
  if hc : s.par curr = curr then s
  else
    compress (s.setParent curr r hc (h ▸ s.size_lt_root curr hc)) r (s.par curr)
      (by rw [root_setParent s curr r _ _ h, ← root_step s curr hc, h])
termination_by above s.size curr
decreasing_by exact above_lt _ _ _ (s.size_lt curr hc)

theorem root_compress (s : DSU n) (r curr : Fin n) (h : s.root curr = r) (y : Fin n) :
    (s.compress r curr h).root y = s.root y := by
  fun_induction compress s r curr h with
  | case1 => rfl
  | case2 s curr h hc ih => rw [ih, root_setParent s curr r _ _ h]

theorem components_compress (s : DSU n) (r curr : Fin n) (h : s.root curr = r) :
    (s.compress r curr h).components = s.components := by
  fun_induction compress s r curr h with
  | case1 => rfl
  | case2 s curr h hc ih => exact ih

theorem compress_keeps (s : DSU n) (r curr : Fin n) (h : s.root curr = r) (y : Fin n)
    (hy : s.par y = r) : (s.compress r curr h).par y = r := by
  fun_induction compress s r curr h with
  | case1 => exact hy
  | case2 s curr h hc ih =>
    apply ih
    show (s.parent.set curr.val r curr.isLt)[y] = r
    rw [get_set]
    split
    · rfl
    · exact hy

/-- Trả về trạng thái sau khi nén và gốc của `x`. -/
def find (s : DSU n) (x : Fin n) : DSU n × Fin n :=
  (s.compress (s.root x) x rfl, s.root x)

@[simp] theorem find_snd (s : DSU n) (x : Fin n) : (s.find x).2 = s.root x := rfl

@[simp] theorem root_find (s : DSU n) (x y : Fin n) : (s.find x).1.root y = s.root y :=
  root_compress _ _ _ _ _

/-- Sau `find x`, đỉnh `x` trỏ thẳng vào gốc (đường đi đã được nén). -/
theorem find_parent (s : DSU n) (x : Fin n) : (s.find x).1.par x = s.root x := by
  show (s.compress (s.root x) x rfl).par x = s.root x
  rw [compress.eq_def]
  split
  · next hc => rw [root_of_isRoot _ _ hc]; exact hc
  · exact compress_keeps _ _ _ _ _ ((get_set _ _ _ _).trans (ite_eq_left rfl))

/-- **Định lý 2.** `find` trả về gốc của lớp và không đổi lớp nào. -/
theorem find_spec (s : DSU n) (x : Fin n) :
    (s.find x).2 = s.root x ∧ s.par ((s.find x).2) = (s.find x).2 ∧ s.Same x (s.find x).2 ∧
      ∀ y z, (s.find x).1.Same y z ↔ s.Same y z :=
  ⟨rfl, parent_root _ _, (root_root _ _).symm, fun y z => by simp [Same]⟩

/-! ## `union` -/

/-- Gắn gốc `small` vào gốc `big`. -/
def link (s : DSU n) (big small : Fin n) (hb : s.par big = big)
    (hs : s.par small = small) (hne : big ≠ small) : DSU n where
  parent := s.parent.set small.val big small.isLt
  size := s.size.set big.val (s.size[big] + s.size[small]) big.isLt
  components := s.components - 1
  size_pos x := by
    rw [get_set]
    split
    · have := s.size_pos big; omega
    · exact s.size_pos x
  size_lt x hx := by
    rw [get_set] at hx
    simp only [get_set]
    by_cases hxs : x = small
    · subst hxs
      have := s.size_pos big
      rw [ite_eq_left rfl, ite_eq_left rfl, ite_eq_right (Ne.symm hne)]; omega
    · rw [ite_eq_right hxs] at hx ⊢
      have hxb : x ≠ big := fun e => hx (e ▸ hb)
      have := s.size_lt x hx
      rw [ite_eq_right hxb]
      split
      · next e => simp only [e] at this; omega
      · exact this
  count := by
    have := countP_flip (fun x : Fin n => decide (s.par x = x))
      (fun x : Fin n => decide ((s.parent.set small.val big small.isLt)[x] = x))
      (List.finRange n) (List.nodup_finRange n) small (List.mem_finRange _)
      (decide_eq_true hs) (by simp only [get_set, ite_eq_left]; exact decide_eq_false hne)
      (fun y hy => by simp only [get_set, ite_eq_right hy])
    simp only [par] at this
    rw [s.count]
    unfold numRoots
    omega

theorem components_link (s : DSU n) (big small : Fin n) (hb : s.par big = big)
    (hs : s.par small = small) (hne : big ≠ small) :
    (s.link big small hb hs hne).components + 1 = s.components := by
  have : 0 < s.components := by
    rw [s.count]
    exact List.countP_pos_iff.mpr ⟨big, List.mem_finRange _, decide_eq_true hb⟩
  show s.components - 1 + 1 = s.components
  omega

theorem root_link (s : DSU n) (big small : Fin n) (hb : s.par big = big)
    (hs : s.par small = small) (hne : big ≠ small) (y : Fin n) :
    (s.link big small hb hs hne).root y = if s.root y = small then big else s.root y := by
  have hget : ∀ z, (s.link big small hb hs hne).par z = if z = small then big else s.par z :=
    fun z => get_set _ _ _ _
  have hbig : (s.link big small hb hs hne).par big = big := by rw [hget, ite_eq_right hne, hb]
  fun_induction root s y with
  | case1 y hy =>
    split
    · next e =>
      have hnew : (s.link big small hb hs hne).par y = big := by rw [hget, ite_eq_left e]
      rw [root_step _ y (by rw [hnew, e]; exact hne), hnew, root_of_isRoot _ _ hbig]
    · next e => exact root_of_isRoot _ _ (by rw [hget, ite_eq_right e]; exact hy)
  | case2 y hy ih =>
    have hys : y ≠ small := fun e => hy (e ▸ hs)
    have hnew : (s.link big small hb hs hne).par y = s.par y := by rw [hget, ite_eq_right hys]
    rw [root_step _ y (by rw [hnew]; exact hy), hnew, ih]

/-- Gốc của `a` vẫn là gốc sau hai lần `find`. -/
theorem isRoot_first (s : DSU n) (a b : Fin n) :
    ((s.find a).1.find b).1.par ((s.find a).2) = (s.find a).2 :=
  isRoot_of_root_eq _ _ (by simp [root_root])

theorem isRoot_second (s : DSU n) (a b : Fin n) :
    ((s.find a).1.find b).1.par (((s.find a).1.find b).2) = ((s.find a).1.find b).2 :=
  isRoot_of_root_eq _ _ (by simp [root_root])

/-- Như `DisjointSetUnion.union`: hai lần `find`, rồi gắn gốc của tập nhỏ vào gốc của tập lớn. -/
def union (s : DSU n) (a b : Fin n) : DSU n × Bool :=
  let fa := s.find a
  let fb := fa.1.find b
  if h : fa.2 = fb.2 then (fb.1, false)
  else if fb.1.size[fa.2] < fb.1.size[fb.2] then
    (fb.1.link fb.2 fa.2 (isRoot_second s a b) (isRoot_first s a b) (Ne.symm h), true)
  else (fb.1.link fa.2 fb.2 (isRoot_first s a b) (isRoot_second s a b) h, true)

theorem merge_eq {u v big small : Fin n} (h : big ≠ small) :
    (if u = small then big else u) = (if v = small then big else v) ↔
      u = v ∨ (u = big ∧ v = small) ∨ (u = small ∧ v = big) := by
  grind

/-- **Định lý 1.** Sau `union a b`, hai đỉnh cùng lớp khi và chỉ khi trước đó chúng cùng lớp,
hoặc một đỉnh cùng lớp với `a` và đỉnh kia cùng lớp với `b`.
Trạng thái sau thuộc kiểu `DSU n` nên vẫn hợp lệ. -/
theorem union_same (s : DSU n) (a b x y : Fin n) :
    (s.union a b).1.Same x y ↔
      s.Same x y ∨ (s.Same x a ∧ s.Same y b) ∨ (s.Same x b ∧ s.Same y a) := by
  unfold union Same
  simp only
  split
  · next h =>
    simp only [find_snd, root_find] at h ⊢
    grind
  · next h =>
    simp only [find_snd, root_find] at h
    split
    all_goals
      rw [root_link, root_link, merge_eq (by simpa using fun e => h (by simp_all))]
      simp only [find_snd, root_find]
      try grind

/-- `union` trả về `false` đúng khi hai đỉnh đã cùng lớp. -/
theorem union_false_iff (s : DSU n) (a b : Fin n) : (s.union a b).2 = false ↔ s.Same a b := by
  unfold union Same
  simp only
  split
  · next h => simpa using h
  · next h =>
    simp only [find_snd, root_find] at h
    split <;> simp [h]

/-- Số lớp giảm đúng 1 khi hợp hai lớp khác nhau, giữ nguyên khi đã cùng lớp. -/
theorem union_components (s : DSU n) (a b : Fin n) :
    (s.union a b).1.components + (if (s.union a b).2 then 1 else 0) = s.components := by
  have h2 : ((s.find a).1.find b).1.components = s.components := by
    simp only [find, components_compress]
  unfold union
  simp only
  split
  · exact h2
  · split
    all_goals
      simp only [ite_true]
      rw [components_link, h2]

end DSU

/-! ## Hệ quả cho Kruskal -/

/-- Nối được từ `x` tới `y` bằng các cạnh (vô hướng) trong `E`. -/
inductive Reach (E : List (Fin n × Fin n)) (x : Fin n) : Fin n → Prop
  | refl : Reach E x x
  | step {y z} : Reach E x y → (y, z) ∈ E ∨ (z, y) ∈ E → Reach E x z

namespace Reach

variable {E F : List (Fin n × Fin n)} {x y z a b : Fin n}

theorem trans (h1 : Reach E x y) (h2 : Reach E y z) : Reach E x z := by
  induction h2 with
  | refl => exact h1
  | step _ e ih => exact ih.step e

theorem symm (h : Reach E x y) : Reach E y x := by
  induction h with
  | refl => exact .refl
  | step _ e ih => exact (Reach.refl.step e.symm).trans ih

theorem mono (hEF : ∀ e ∈ E, e ∈ F) (h : Reach E x y) : Reach F x y := by
  induction h with
  | refl => exact .refl
  | step _ e ih => exact ih.step (e.imp (hEF _) (hEF _))

/-- Thêm cạnh `(a, b)` thì chỉ hai vùng chứa `a` và `b` nhập làm một. -/
theorem snoc :
    Reach (E ++ [(a, b)]) x y ↔
      Reach E x y ∨ (Reach E x a ∧ Reach E y b) ∨ (Reach E x b ∧ Reach E y a) := by
  constructor
  · intro h
    induction h with
    | refl => exact .inl .refl
    | @step y z _ e ih =>
      simp only [List.mem_append, List.mem_singleton, Prod.mk.injEq] at e
      rcases e with (e | ⟨rfl, rfl⟩) | (e | ⟨rfl, rfl⟩)
      case inl.inr =>
        rcases ih with h | ⟨h, _⟩ | ⟨h, _⟩
        · exact .inr (.inl ⟨h, .refl⟩)
        · exact .inr (.inl ⟨h, .refl⟩)
        · exact .inl h
      case inr.inr =>
        rcases ih with h | ⟨h, _⟩ | ⟨h, _⟩
        · exact .inr (.inr ⟨h, .refl⟩)
        · exact .inl h
        · exact .inr (.inr ⟨h, .refl⟩)
      all_goals
        have hyz : Reach E y z := Reach.refl.step (by first | exact .inl e | exact .inr e)
        rcases ih with h | ⟨h, k⟩ | ⟨h, k⟩
        · exact .inl (h.trans hyz)
        · exact .inr (.inl ⟨h, hyz.symm.trans k⟩)
        · exact .inr (.inr ⟨h, hyz.symm.trans k⟩)
  · have sub : ∀ {u v}, Reach E u v → Reach (E ++ [(a, b)]) u v :=
      fun h => h.mono fun _ he => List.mem_append_left _ he
    have hab : Reach (E ++ [(a, b)]) a b :=
      Reach.refl.step (.inl (List.mem_append_right _ (List.mem_singleton.mpr rfl)))
    rintro (h | ⟨h, k⟩ | ⟨h, k⟩)
    · exact sub h
    · exact (sub h).trans (hab.trans (sub k).symm)
    · exact (sub h).trans (hab.symm.trans (sub k).symm)

end Reach

/-- Một bước Kruskal: hợp hai đầu, giữ cạnh nếu `union` trả về `true`. -/
def kruskalStep (acc : DSU n × List (Fin n × Fin n)) (e : Fin n × Fin n) :
    DSU n × List (Fin n × Fin n) :=
  let r := acc.1.union e.1 e.2
  (r.1, if r.2 then acc.2 ++ [e] else acc.2)

/-- Xử lý lần lượt các cạnh từ trạng thái mỗi đỉnh một lớp: (trạng thái, các cạnh được chọn). -/
def kruskal (edges : List (Fin n × Fin n)) : DSU n × List (Fin n × Fin n) :=
  edges.foldl kruskalStep (DSU.init n, [])

/-- Rừng: cạnh được thêm sau luôn nối hai đỉnh mà các cạnh trước chưa nối được. -/
inductive Forest : List (Fin n × Fin n) → Prop
  | nil : Forest []
  | snoc {F a b} : Forest F → ¬ Reach F a b → Forest (F ++ [(a, b)])

/-- Bất biến của Kruskal khi đã xử lý danh sách cạnh `P`. -/
structure Good (P : List (Fin n × Fin n)) (acc : DSU n × List (Fin n × Fin n)) : Prop where
  state : ∀ x y, acc.1.Same x y ↔ Reach P x y
  chosen : ∀ x y, Reach acc.2 x y ↔ Reach P x y
  forest : Forest acc.2
  count : acc.1.components + acc.2.length = n

theorem good_init : Good (n := n) [] (DSU.init n, []) := by
  have h : ∀ x y : Fin n, (DSU.init n).Same x y ↔ Reach [] x y := by
    intro x y
    have hr : ∀ z : Fin n, (DSU.init n).root z = z :=
      fun z => DSU.root_of_isRoot _ _ (by simp [DSU.init])
    unfold DSU.Same
    rw [hr, hr]
    constructor
    · rintro rfl; exact .refl
    · intro p
      induction p with
      | refl => rfl
      | step _ e => simp at e
  refine ⟨h, fun _ _ => Iff.rfl, .nil, ?_⟩
  show n + 0 = n
  omega

theorem good_step {P : List (Fin n × Fin n)} {acc : DSU n × List (Fin n × Fin n)}
    (g : Good P acc) (e : Fin n × Fin n) : Good (P ++ [e]) (kruskalStep acc e) := by
  obtain ⟨a, b⟩ := e
  have hstate : ∀ x y, (acc.1.union a b).1.Same x y ↔ Reach (P ++ [(a, b)]) x y := by
    intro x y
    simp only [DSU.union_same, g.state, Reach.snoc]
  have hcount := DSU.union_components acc.1 a b
  have hold := g.count
  unfold kruskalStep
  simp only
  cases hu : (acc.1.union a b).2
  · have hab : Reach P a b := (g.state a b).mp ((DSU.union_false_iff _ _ _).mp hu)
    have same : ∀ x y, Reach (P ++ [(a, b)]) x y ↔ Reach P x y := by
      intro x y
      rw [Reach.snoc]
      refine ⟨?_, .inl⟩
      rintro (h | ⟨h, k⟩ | ⟨h, k⟩)
      · exact h
      · exact h.trans (hab.trans k.symm)
      · exact h.trans (hab.symm.trans k.symm)
    rw [hu] at hcount
    exact ⟨hstate, fun x y => (g.chosen x y).trans (same x y).symm, g.forest,
      by simp at hcount ⊢; omega⟩
  · have hab : ¬ Reach acc.2 a b := by
      intro h
      have := (DSU.union_false_iff _ _ _).mpr ((g.state a b).mpr ((g.chosen a b).mp h))
      simp [hu] at this
    rw [hu] at hcount
    refine ⟨hstate, fun x y => ?_, g.forest.snoc hab, by simp at hcount ⊢; omega⟩
    simp only [ite_true, Reach.snoc, g.chosen]

theorem good_kruskal (edges : List (Fin n × Fin n)) : Good edges (kruskal edges) := by
  have h : ∀ (E P : List (Fin n × Fin n)) (acc), Good P acc →
      Good (P ++ E) (E.foldl kruskalStep acc) := by
    intro E
    induction E with
    | nil => intro P acc g; simpa using g
    | cons e E ih =>
      intro P acc g
      simpa using ih (P ++ [e]) _ (good_step g e)
  unfold kruskal
  simpa using h edges [] _ good_init

/-- **Định lý 3.** Sau khi xử lý các cạnh, hai đỉnh cùng lớp ⇔ nối được bằng các cạnh đó. -/
theorem kruskal_connected (edges : List (Fin n × Fin n)) (x y : Fin n) :
    (kruskal edges).1.Same x y ↔ Reach edges x y :=
  (good_kruskal edges).state x y

/-- Các cạnh được chọn không khép chu trình, nối được đúng những cặp mà mọi cạnh nối được,
và số lớp cộng số cạnh chọn bằng `n`. -/
theorem kruskal_forest (edges : List (Fin n × Fin n)) :
    Forest (kruskal edges).2 ∧ (∀ x y, Reach (kruskal edges).2 x y ↔ Reach edges x y) ∧
      (kruskal edges).1.components + (kruskal edges).2.length = n :=
  have g := good_kruskal edges
  ⟨g.forest, g.chosen, g.count⟩

end FiberNet

#print axioms FiberNet.DSU.union_same
#print axioms FiberNet.DSU.find_spec
#print axioms FiberNet.DSU.find_parent
#print axioms FiberNet.kruskal_connected
#print axioms FiberNet.DSU.union_components
#print axioms FiberNet.kruskal_forest
