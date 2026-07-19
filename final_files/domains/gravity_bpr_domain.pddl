; scenarios/gravity_bpr_domain.pddl
; Every numeric dependency chain is split into its own action: within a single
; action's effect block, all assignments apply simultaneously against the
; PRE-action state, so an assignment can never read a value computed by a
; sibling assignment in the same block -- it would read the stale pre-action
; value instead. Confirmed empirically: an earlier version that computed
; volume+ratio in one action (and bpr-time+speed-kph in another) produced
; ratio=0 for every edge, because ratio's expression read volume's pre-action
; value (0), not the value volume was being assigned to in the same effect.
(define (domain gravity-bpr)
  (:requirements :typing :fluents :time :negative-preconditions)

  (:types node)

  (:predicates
    (adjacent      ?a - node ?b - node)
    (volume-done   ?a - node ?b - node)
    (ratio-done    ?a - node ?b - node)
    (ratio-capped  ?a - node ?b - node)
    (bpr-time-done ?a - node ?b - node)
    (speed-done    ?a - node ?b - node)
    (speed-tracked ?a - node ?b - node)
  )

  (:functions
    (T ?a - node ?b - node)
    (maxT)
    (peak-flow)
    (capacity ?a - node ?b - node)
    (t0       ?a - node ?b - node)
    (length   ?a - node ?b - node)
    (volume   ?a - node ?b - node)
    (ratio    ?a - node ?b - node)
    (bpr-time ?a - node ?b - node)
    (speed-kph ?a - node ?b - node)
    (clock)
  )

  (:process tick
    :parameters ()
    :precondition (and)
    :effect (increase (clock) #t)
  )

  (:action compute-volume
    :parameters (?a - node ?b - node)
    :precondition (and (adjacent ?a ?b) (not (volume-done ?a ?b)))
    :effect (and
      (volume-done ?a ?b)
      (assign (volume ?a ?b) (* (/ (T ?a ?b) (maxT)) (peak-flow)))
    )
  )

  (:action compute-ratio
    :parameters (?a - node ?b - node)
    :precondition (and (volume-done ?a ?b) (not (ratio-done ?a ?b)))
    :effect (and
      (ratio-done ?a ?b)
      (assign (ratio ?a ?b) (/ (volume ?a ?b) (capacity ?a ?b)))
    )
  )

  (:event cap-ratio-needed
    :parameters (?a - node ?b - node)
    :precondition (and (ratio-done ?a ?b) (not (ratio-capped ?a ?b)) (> (ratio ?a ?b) 2.0))
    :effect (and (ratio-capped ?a ?b) (assign (ratio ?a ?b) 2.0))
  )

  (:event cap-ratio-not-needed
    :parameters (?a - node ?b - node)
    :precondition (and (ratio-done ?a ?b) (not (ratio-capped ?a ?b)) (<= (ratio ?a ?b) 2.0))
    :effect (ratio-capped ?a ?b)
  )

  (:action compute-bpr-time
    :parameters (?a - node ?b - node)
    :precondition (and (ratio-capped ?a ?b) (not (bpr-time-done ?a ?b)))
    :effect (and
      (bpr-time-done ?a ?b)
      (assign (bpr-time ?a ?b) (* (t0 ?a ?b) (+ 1 (* 0.15 (^ (ratio ?a ?b) 4)))))
    )
  )

  (:action compute-speed
    :parameters (?a - node ?b - node)
    :precondition (and (bpr-time-done ?a ?b) (not (speed-done ?a ?b)))
    :effect (and
      (speed-done ?a ?b)
      (assign (speed-kph ?a ?b) (* (/ (length ?a ?b) (bpr-time ?a ?b)) 3.6))
    )
  )

  (:event track-speed
    :parameters (?a - node ?b - node)
    :precondition (and (speed-done ?a ?b) (not (speed-tracked ?a ?b)) (>= (speed-kph ?a ?b) 0))
    :effect (speed-tracked ?a ?b)
  )
)
