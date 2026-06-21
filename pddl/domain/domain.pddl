(define (domain urban-traffic)
  (:requirements :typing :fluents :time :negative-preconditions)

  ; ── TYPES ─────────────────────────────────────────────────────────────────
  (:types
    street - node
    ; traffic-light - node  ; DISABLED: semafori rimossi per city-scale planning
    car
  )

  ; ── PREDICATES ────────────────────────────────────────────────────────────
  (:predicates
    (adjacent     ?a - node ?b - node)

    (at           ?c - car  ?n - node)
    (moving       ?c - car)
    (on-segment   ?c - car  ?n - node)   ; solo destinazione — elimina parametro ?from (O(N^3)→O(N^2))
  )

  ; ── FUNCTIONS ─────────────────────────────────────────────────────────────
  (:functions
    (speed-limit  ?a - node ?b - node)
    (distance     ?a - node ?b - node)

    (speed          ?c - car)
    (distance-moved ?c - car)
    (segment-dist   ?c - car)

    (total-distance ?c - car)
    (global-timer)
  )

  ; ── GLOBAL TIMER ──────────────────────────────────────────────────────────
  (:process tick-timer
    :parameters ()
    :precondition (and)
    :effect (and (increase (global-timer) #t))
  )

  ; ── CAR MOTION ───────────────────────────────────────────────────────────
  (:process constant-motion
    :parameters (?c - car)
    :precondition (and
      (moving ?c)
      (< (distance-moved ?c) (segment-dist ?c))
    )
    :effect (and
      (increase (distance-moved ?c) (* #t (speed ?c)))
      (increase (total-distance ?c) (* #t (speed ?c)))
    )
  )

  ; ── PARTENZA ──────────────────────────────────────────────────────────────
  ; Parametri: 2 nodi → O(N^2) istanze
  (:action drive-from-street
    :parameters (?c - car ?a - street ?b - node)
    :precondition (and (at ?c ?a) (adjacent ?a ?b) (not (moving ?c)))
    :effect (and
      (not (at ?c ?a)) (moving ?c) (on-segment ?c ?b)
      (assign (distance-moved ?c) 0)
      (assign (speed ?c) (speed-limit ?a ?b))
      (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  ; ── CONTINUAZIONE ─────────────────────────────────────────────────────────
  ; Parametri: 2 nodi → O(N^2) istanze  (prima era 3 nodi → O(N^3))
  (:action drive-through-street
    :parameters (?c - car ?a - street ?b - node)
    :precondition (and
      (moving ?c)
      (on-segment ?c ?a)
      (adjacent ?a ?b)
      (>= (distance-moved ?c) (segment-dist ?c))
    )
    :effect (and
      (not (on-segment ?c ?a)) (on-segment ?c ?b)
      (assign (distance-moved ?c) 0)
      (assign (speed ?c) (speed-limit ?a ?b))
      (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  ; ── STOP A DESTINAZIONE ───────────────────────────────────────────────────
  (:action stop-at-destination
    :parameters (?c - car ?to - node)
    :precondition (and
      (moving ?c)
      (on-segment ?c ?to)
      (>= (distance-moved ?c) (segment-dist ?c))
    )
    :effect (and
      (at ?c ?to) (not (moving ?c)) (not (on-segment ?c ?to))
      (assign (speed ?c) 0)
    )
  )

)
