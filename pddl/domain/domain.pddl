(define (domain urban-traffic)
  (:requirements :typing :fluents :time :negative-preconditions)

  ; ── TYPES ─────────────────────────────────────────────────────────────────
  (:types
    traffic-light street crossing - node
    car
  )

  ; ── PREDICATES ────────────────────────────────────────────────────────────
  (:predicates
    (adjacent     ?a - node ?b - node)
    (has-stop     ?n - node)

    (light-green  ?s - traffic-light)
    (light-yellow ?s - traffic-light)
    (light-red    ?s - traffic-light)

    (at           ?c - car  ?n - node)
    (moving       ?c - car)
    (on-segment   ?c - car  ?a - node ?b - node)

    (ped-active   ?p - crossing)
    (ped-done     ?p - crossing)
  )

  ; ── FUNCTIONS ─────────────────────────────────────────────────────────────
  (:functions
    (signal-timer ?s - traffic-light)
    (green-dur    ?s - traffic-light)
    (yellow-dur   ?s - traffic-light)
    (red-dur      ?s - traffic-light)

    (speed-limit  ?a - node ?b - node)
    (distance     ?a - node ?b - node)

    (speed          ?c - car)
    (distance-moved ?c - car)
    (segment-dist   ?c - car)

    (ped-timer  ?p - crossing)
    (ped-start  ?p - crossing)
    (ped-dur    ?p - crossing)

    ; ── NEW FUNCTIONS FOR MAXIMIZATION ──
    (total-distance ?c - car)
    (global-timer)
  )

  ; ── GLOBAL TIMER ──────────────────────────────────────────────────────────
  (:process tick-timer
    :parameters ()
    :precondition (and)
    :effect (and (increase (global-timer) #t))
  )

  ; ── TRAFFIC LIGHTS & PEDESTRIANS ──────────────────────────────────────────

  (:process tick-signal
    :parameters (?s - traffic-light)
    :precondition (and)
    :effect (and (increase (signal-timer ?s) #t))
  )

  (:event red-to-green
    :parameters (?s - traffic-light)
    :precondition (and (light-red ?s) (>= (signal-timer ?s) (red-dur ?s)))
    :effect (and (not (light-red ?s)) (light-green ?s) (assign (signal-timer ?s) 0))
  )

  (:event green-to-yellow
    :parameters (?s - traffic-light)
    :precondition (and (light-green ?s) (>= (signal-timer ?s) (green-dur ?s)))
    :effect (and (not (light-green ?s)) (light-yellow ?s) (assign (signal-timer ?s) 0))
  )

  (:event yellow-to-red
    :parameters (?s - traffic-light)
    :precondition (and (light-yellow ?s) (>= (signal-timer ?s) (yellow-dur ?s)))
    :effect (and (not (light-yellow ?s)) (light-red ?s) (assign (signal-timer ?s) 0))
  )

  (:process tick-crossing
    :parameters (?p - crossing)
    :precondition (and (not (ped-done ?p)))
    :effect (and (increase (ped-timer ?p) #t))
  )

  (:event ped-starts
    :parameters (?p - crossing)
    :precondition (and (not (ped-active ?p)) (not (ped-done ?p)) (>= (ped-timer ?p) (ped-start ?p)))
    :effect (and (ped-active ?p))
  )

  (:event ped-ends
    :parameters (?p - crossing)
    :precondition (and (ped-active ?p) (>= (ped-timer ?p) (+ (ped-start ?p) (ped-dur ?p))))
    :effect (and (not (ped-active ?p)) (ped-done ?p))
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

  ; ── AUTOMATIC STOP (Blocked node) ─────────────────────────────────────────

  (:event auto-stop-blocked
    :parameters (?c - car ?from - node ?to - node)
    :precondition (and 
      (moving ?c) 
      (on-segment ?c ?from ?to) 
      (>= (distance-moved ?c) (segment-dist ?c))
      (or 
        (and (exists (?tl - traffic-light) (= ?to ?tl)) (not (light-green ?to)))
        (and (exists (?cr - crossing) (= ?to ?cr)) (ped-active ?to))
        (has-stop ?to)
      )
    )
    :effect (and 
      (not (moving ?c)) (not (on-segment ?c ?from ?to)) (at ?c ?to) (assign (speed ?c) 0)
    )
  )

  ; ── PARTENZE (DA FERMO) ───────────────────────────────────────────────────

  (:action drive-from-street
    :parameters (?c - car ?a - street ?b - node)
    :precondition (and (at ?c ?a) (adjacent ?a ?b) (not (moving ?c)))
    :effect (and
      (not (at ?c ?a)) (moving ?c) (on-segment ?c ?a ?b)
      (assign (distance-moved ?c) 0) (assign (speed ?c) (speed-limit ?a ?b)) (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  (:action drive-from-signal
    :parameters (?c - car ?a - traffic-light ?b - node)
    :precondition (and (at ?c ?a) (adjacent ?a ?b) (not (moving ?c)) (light-green ?a))
    :effect (and
      (not (at ?c ?a)) (moving ?c) (on-segment ?c ?a ?b)
      (assign (distance-moved ?c) 0) (assign (speed ?c) (speed-limit ?a ?b)) (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  (:action drive-from-crossing
    :parameters (?c - car ?a - crossing ?b - node)
    :precondition (and (at ?c ?a) (adjacent ?a ?b) (not (moving ?c)) (not (ped-active ?a)))
    :effect (and
      (not (at ?c ?a)) (moving ?c) (on-segment ?c ?a ?b)
      (assign (distance-moved ?c) 0) (assign (speed ?c) (speed-limit ?a ?b)) (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  ; ── CONTINUAZIONE (DRIVE THROUGH) ─────────────────────────────────────────

  (:action drive-through-street
    :parameters (?c - car ?a - street ?b - node ?from - node)
    :precondition (and (moving ?c) (on-segment ?c ?from ?a) (adjacent ?a ?b) (>= (distance-moved ?c) (segment-dist ?c)))
    :effect (and
      (not (on-segment ?c ?from ?a)) (on-segment ?c ?a ?b)
      (assign (distance-moved ?c) 0) (assign (speed ?c) (speed-limit ?a ?b)) (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  (:action drive-through-signal
    :parameters (?c - car ?a - traffic-light ?b - node ?from - node)
    :precondition (and (moving ?c) (on-segment ?c ?from ?a) (adjacent ?a ?b) (>= (distance-moved ?c) (segment-dist ?c)) (light-green ?a))
    :effect (and
      (not (on-segment ?c ?from ?a)) (on-segment ?c ?a ?b)
      (assign (distance-moved ?c) 0) (assign (speed ?c) (speed-limit ?a ?b)) (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  (:action drive-through-crossing
    :parameters (?c - car ?a - crossing ?b - node ?from - node)
    :precondition (and (moving ?c) (on-segment ?c ?from ?a) (adjacent ?a ?b) (>= (distance-moved ?c) (segment-dist ?c)) (not (ped-active ?a)))
    :effect (and
      (not (on-segment ?c ?from ?a)) (on-segment ?c ?a ?b)
      (assign (distance-moved ?c) 0) (assign (speed ?c) (speed-limit ?a ?b)) (assign (segment-dist ?c) (distance ?a ?b))
    )
  )

  (:action stop-at-destination
    :parameters (?c - car ?from - node ?to - node)
    :precondition (and 
      (moving ?c) 
      (on-segment ?c ?from ?to) 
      (>= (distance-moved ?c) (segment-dist ?c))
      (not (exists (?b - node) (adjacent ?to ?b)))
    )
    :effect (and (at ?c ?to) (not (moving ?c)) (not (on-segment ?c ?from ?to)) (assign (speed ?c) 0))
  )

)
