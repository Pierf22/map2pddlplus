; scenarios/gravity_T_domain.pddl
; toward-poi{1,2,3} are precomputed static facts (they only depend on already-known
; dist-poi* values, same as distance/capacity elsewhere in this project -- an earlier
; version tried to resolve them via :event, which forced 6 extra (?a ?b - node)
; schemas and blew up ENHSP's grounder (OutOfMemoryError at 12GB heap on the real
; 2295-edge graph). Keeping only compute-T + track-T parameterized by (?a ?b - node)
; grounds cleanly to ~2x2295 items, the same order of magnitude as dijkstra_domain.pddl.
(define (domain gravity-T)
  (:requirements :typing :fluents :time :negative-preconditions)

  (:types node)

  (:predicates
    (adjacent ?a - node ?b - node)
    (T-done   ?a - node ?b - node)
    (T-tracked ?a - node ?b - node)
  )

  (:functions
    (dist-poi1 ?n - node)
    (dist-poi2 ?n - node)
    (dist-poi3 ?n - node)
    (weight-poi1)
    (weight-poi2)
    (weight-poi3)
    (alpha)
    (gamma)
    (dist-scale)
    (toward-poi1 ?a - node ?b - node)
    (toward-poi2 ?a - node ?b - node)
    (toward-poi3 ?a - node ?b - node)
    (T ?a - node ?b - node)
    (clock)
  )

  (:process tick
    :parameters ()
    :precondition (and)
    :effect (increase (clock) #t)
  )

  (:action compute-T
    :parameters (?a - node ?b - node)
    :precondition (and (adjacent ?a ?b) (not (T-done ?a ?b)))
    :effect (and
      (T-done ?a ?b)
      (assign (T ?a ?b)
        (+
          (* (/ (weight-poi1)
                (^ (+ 1 (/ (+ (* (toward-poi1 ?a ?b) (dist-poi1 ?b))
                              (* (- 1 (toward-poi1 ?a ?b)) (dist-poi1 ?a)))
                           (dist-scale)))
                   (alpha)))
             (+ 1 (* (gamma) (- (* 2 (toward-poi1 ?a ?b)) 1))))
          (+
            (* (/ (weight-poi2)
                  (^ (+ 1 (/ (+ (* (toward-poi2 ?a ?b) (dist-poi2 ?b))
                                (* (- 1 (toward-poi2 ?a ?b)) (dist-poi2 ?a)))
                             (dist-scale)))
                     (alpha)))
               (+ 1 (* (gamma) (- (* 2 (toward-poi2 ?a ?b)) 1))))
            (* (/ (weight-poi3)
                  (^ (+ 1 (/ (+ (* (toward-poi3 ?a ?b) (dist-poi3 ?b))
                                (* (- 1 (toward-poi3 ?a ?b)) (dist-poi3 ?a)))
                             (dist-scale)))
                     (alpha)))
               (+ 1 (* (gamma) (- (* 2 (toward-poi3 ?a ?b)) 1))))
          )
        )
      )
    )
  )

  (:event track-T
    :parameters (?a - node ?b - node)
    :precondition (and (T-done ?a ?b) (not (T-tracked ?a ?b)) (>= (T ?a ?b) 0))
    :effect (T-tracked ?a ?b)
  )
)
