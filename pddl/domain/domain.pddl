(define (domain urban-traffic)
  (:requirements :typing :fluents :time :negative-preconditions)

  ; ── TYPES ─────────────────────────────────────────────────────────────────
  ; traffic-light, street, crossing are subtypes of node (graph vertices).
  ; car is an independent type.
  (:types
    traffic-light street crossing - node
    car
  )

  ; ── PREDICATES ────────────────────────────────────────────────────────────
  (:predicates
    (adjacent     ?a - node ?b - node)     ; directed road edge a→b

    ; Traffic light phase — exactly one holds per light at any time
    (light-green  ?s - traffic-light)
    (light-yellow ?s - traffic-light)
    (light-red    ?s - traffic-light)

    ; Car state
    (at           ?c - car  ?n - node)     ; car stopped at node n
    (moving       ?c - car)                ; car is in motion on a segment
    (heading-to   ?c - car  ?b - node)     ; current destination node
    (decelerating ?c - car)                ; car is braking

    ; Pedestrian crossing state
    (ped-active   ?p - crossing)           ; pedestrians currently crossing
    (ped-done     ?p - crossing)           ; crossing event has ended
  )

  ; ── FUNCTIONS ─────────────────────────────────────────────────────────────
  (:functions
    ; Traffic light timing
    (signal-timer ?s - traffic-light)
    (green-dur    ?s - traffic-light)
    (yellow-dur   ?s - traffic-light)
    (red-dur      ?s - traffic-light)

    ; Road geometry (static — set in problem init)
    (speed-limit  ?a - node ?b - node)    ; legal speed limit on arc a→b (m/s)
    (distance     ?a - node ?b - node)    ; arc length a→b (m)

    ; Car kinematics
    (speed          ?c - car)             ; current speed (m/s)
    (speed-cap      ?c - car)             ; speed limit for current segment (m/s)
    (accel          ?c - car)             ; acceleration rate (m/s²)
    (decel          ?c - car)             ; deceleration rate (m/s²)
    (distance-moved ?c - car)             ; distance travelled on current segment (m)
    (segment-dist   ?c - car)             ; total length of current segment (m)
    (brake-from     ?c - car)             ; distance-moved threshold for braking
    (brake-dist     ?c - car)             ; stopping distance (m)

    ; Pedestrian crossing timing
    (ped-timer  ?p - crossing)
    (ped-start  ?p - crossing)            ; time pedestrians start crossing (s)
    (ped-dur    ?p - crossing)            ; crossing duration (s)
  )

  ; ── TRAFFIC LIGHTS ────────────────────────────────────────────────────────

  ; Continuous timer — runs for every traffic light, unconditionally
  (:process tick-signal
    :parameters (?s - traffic-light)
    :precondition (and)
    :effect (and (increase (signal-timer ?s) #t))
  )

  (:event red-to-green
    :parameters (?s - traffic-light)
    :precondition (and
      (light-red ?s)
      (>= (signal-timer ?s) (red-dur ?s))
    )
    :effect (and
      (not (light-red ?s))
      (light-green ?s)
      (assign (signal-timer ?s) 0)
    )
  )

  (:event green-to-yellow
    :parameters (?s - traffic-light)
    :precondition (and
      (light-green ?s)
      (>= (signal-timer ?s) (green-dur ?s))
    )
    :effect (and
      (not (light-green ?s))
      (light-yellow ?s)
      (assign (signal-timer ?s) 0)
    )
  )

  (:event yellow-to-red
    :parameters (?s - traffic-light)
    :precondition (and
      (light-yellow ?s)
      (>= (signal-timer ?s) (yellow-dur ?s))
    )
    :effect (and
      (not (light-yellow ?s))
      (light-red ?s)
      (assign (signal-timer ?s) 0)
    )
  )

  ; ── PEDESTRIAN CROSSINGS ──────────────────────────────────────────────────

  ; Pedestrian timer — runs until the crossing event has ended
  (:process tick-crossing
    :parameters (?p - crossing)
    :precondition (and (not (ped-done ?p)))
    :effect (and (increase (ped-timer ?p) #t))
  )

  (:event ped-starts
    :parameters (?p - crossing)
    :precondition (and
      (not (ped-active ?p))
      (not (ped-done   ?p))
      (>= (ped-timer ?p) (ped-start ?p))
    )
    :effect (and (ped-active ?p))
  )

  (:event ped-ends
    :parameters (?p - crossing)
    :precondition (and
      (ped-active ?p)
      (>= (ped-timer ?p) (+ (ped-start ?p) (ped-dur ?p)))
    )
    :effect (and
      (not (ped-active ?p))
      (ped-done ?p)
    )
  )

  ; ── CAR MOTION ────────────────────────────────────────────────────────────

  ; Accelerate while below the segment speed limit.
  ; Splits into two processes to avoid repeated event firings at the limit.
  (:process accelerating
    :parameters (?c - car)
    :precondition (and
      (moving ?c)
      (not (decelerating ?c))
      (< (speed ?c) (speed-cap ?c))
    )
    :effect (and
      (increase (speed ?c)          (* #t (accel ?c)))
      (increase (distance-moved ?c) (* #t (speed ?c)))
    )
  )

  ; Cruise at constant speed-cap (no acceleration, no speed events needed).
  (:process cruising
    :parameters (?c - car)
    :precondition (and
      (moving ?c)
      (not (decelerating ?c))
      (>= (speed ?c) (speed-cap ?c))
    )
    :effect (and
      (increase (distance-moved ?c) (* #t (speed-cap ?c)))
    )
  )

  ; Brake: decelerate while speed > 0
  (:process braking
    :parameters (?c - car)
    :precondition (and
      (moving ?c)
      (decelerating ?c)
      (> (speed ?c) 0)
    )
    :effect (and
      (decrease (speed ?c)          (* #t (decel ?c)))
      (increase (distance-moved ?c) (* #t (speed ?c)))
    )
  )

  ; Clamp speed to 0 when braking pushes it below zero
  (:event speed-floor
    :parameters (?c - car)
    :precondition (and
      (decelerating ?c)
      (<= (speed ?c) 0)
    )
    :effect (and (assign (speed ?c) 0))
  )

  ; Trigger braking when approaching a red or yellow traffic light.
  ; Only needs (?c, ?b) — source node is not required because brake-from is
  ; precomputed at drive start: brake-from = segment-dist - brake-dist.
  (:event brake-for-red
    :parameters (?c - car ?b - traffic-light)
    :precondition (and
      (moving ?c)
      (heading-to ?c ?b)
      (not (decelerating ?c))
      (not (light-green ?b))
      (>= (distance-moved ?c) (brake-from ?c))
    )
    :effect (and (decelerating ?c))
  )

  ; Trigger braking when approaching an active pedestrian crossing
  (:event brake-for-crossing
    :parameters (?c - car ?b - crossing)
    :precondition (and
      (moving ?c)
      (heading-to ?c ?b)
      (not (decelerating ?c))
      (ped-active ?b)
      (>= (distance-moved ?c) (brake-from ?c))
    )
    :effect (and (decelerating ?c))
  )

  ; ── CAR ACTIONS ───────────────────────────────────────────────────────────
  ; Each drive action precomputes segment-dist and brake-from so that
  ; arrival and braking events need only the car and destination node as
  ; parameters — reducing grounding from O(|node|²) to O(|node|).

  ; Start driving from a plain street node
  (:action drive-from-street
    :parameters (?c - car ?a - street ?b - node)
    :precondition (and
      (at ?c ?a)
      (adjacent ?a ?b)
      (not (moving ?c))
    )
    :effect (and
      (not (at ?c ?a))
      (moving ?c)
      (heading-to ?c ?b)
      (not (decelerating ?c))
      (assign (distance-moved ?c) 0)
      (assign (speed ?c)          5)
      (assign (speed-cap ?c)      (speed-limit ?a ?b))
      (assign (segment-dist ?c)   (distance    ?a ?b))
      (assign (brake-from ?c)     (- (distance ?a ?b) (brake-dist ?c)))
    )
  )

  ; Start driving from a green traffic light
  (:action drive-from-signal
    :parameters (?c - car ?a - traffic-light ?b - node)
    :precondition (and
      (at ?c ?a)
      (adjacent ?a ?b)
      (not (moving ?c))
      (light-green ?a)
    )
    :effect (and
      (not (at ?c ?a))
      (moving ?c)
      (heading-to ?c ?b)
      (not (decelerating ?c))
      (assign (distance-moved ?c) 0)
      (assign (speed ?c)          5)
      (assign (speed-cap ?c)      (speed-limit ?a ?b))
      (assign (segment-dist ?c)   (distance    ?a ?b))
      (assign (brake-from ?c)     (- (distance ?a ?b) (brake-dist ?c)))
    )
  )

  ; Start driving from an unoccupied pedestrian crossing
  (:action drive-from-crossing
    :parameters (?c - car ?a - crossing ?b - node)
    :precondition (and
      (at ?c ?a)
      (adjacent ?a ?b)
      (not (moving ?c))
      (not (ped-active ?a))
    )
    :effect (and
      (not (at ?c ?a))
      (moving ?c)
      (heading-to ?c ?b)
      (not (decelerating ?c))
      (assign (distance-moved ?c) 0)
      (assign (speed ?c)          5)
      (assign (speed-cap ?c)      (speed-limit ?a ?b))
      (assign (segment-dist ?c)   (distance    ?a ?b))
      (assign (brake-from ?c)     (- (distance ?a ?b) (brake-dist ?c)))
    )
  )

  ; ── ARRIVAL EVENTS ────────────────────────────────────────────────────────

  ; Car coasts into its destination (distance-moved reached segment-dist)
  (:event car-arrives
    :parameters (?c - car ?b - node)
    :precondition (and
      (moving ?c)
      (heading-to ?c ?b)
      (>= (distance-moved ?c) (segment-dist ?c))
    )
    :effect (and
      (at ?c ?b)
      (not (moving ?c))
      (not (heading-to ?c ?b))
      (not (decelerating ?c))
      (assign (speed ?c) 0)
    )
  )

  ; Car braked to a full stop within brake-dist of its destination
  (:event car-arrives-braked
    :parameters (?c - car ?b - node)
    :precondition (and
      (moving ?c)
      (heading-to ?c ?b)
      (decelerating ?c)
      (<= (speed ?c) 0)
      (>= (distance-moved ?c) (brake-from ?c))
    )
    :effect (and
      (at ?c ?b)
      (not (moving ?c))
      (not (heading-to ?c ?b))
      (not (decelerating ?c))
      (assign (speed ?c)          0)
      (assign (distance-moved ?c) 0)
    )
  )

)
