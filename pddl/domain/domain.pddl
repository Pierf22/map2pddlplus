(define (domain urban-traffic)
  (:requirements :typing :fluents :time :negative-preconditions
                 :timed-initial-literals)

  (:types
    semaforo via passaggio - nodo
    macchina
  )

  (:predicates
    (adjacent        ?n1 - nodo ?n2 - nodo)
    (verde           ?s - semaforo)
    (giallo          ?s - semaforo)
    (rosso           ?s - semaforo)
    (at-car          ?c - macchina ?n - nodo)
    (moving-car      ?c - macchina)
    (moving-path-car ?c - macchina ?a - nodo ?b - nodo)
    (ped-crossing    ?p - passaggio)
    (ped-done        ?p - passaggio)
    (decelerating    ?c - macchina)
  )

  (:functions
    (phase-timer      ?s - semaforo)
    (verde-dur        ?s - semaforo)
    (giallo-dur       ?s - semaforo)
    (rosso-dur        ?s - semaforo)
    (current-speed    ?c - macchina)
    (acceleration     ?c - macchina)
    (deceleration     ?c - macchina)
    (speed-limit      ?a - nodo ?b - nodo)
    (distance         ?a - nodo ?b - nodo)
    (moved-distance   ?c - macchina)
    (ped-timer        ?p - passaggio)
    (ped-start        ?p - passaggio)
    (ped-duration     ?p - passaggio)
    (brake-distance   ?c - macchina)
  )

  ; ---------------------------------------------------------------
  ;  SEMAFORI
  ; ---------------------------------------------------------------

  (:process tickTimer
    :parameters (?s - semaforo)
    :precondition (and)
    :effect (and (increase (phase-timer ?s) #t))
  )

  (:event redToGreen
    :parameters (?s - semaforo)
    :precondition (and
      (rosso ?s)
      (>= (phase-timer ?s) (rosso-dur ?s))
    )
    :effect (and
      (not (rosso ?s))
      (verde ?s)
      (assign (phase-timer ?s) 0)
    )
  )

  (:event greenToYellow
    :parameters (?s - semaforo)
    :precondition (and
      (verde ?s)
      (>= (phase-timer ?s) (verde-dur ?s))
    )
    :effect (and
      (not (verde ?s))
      (giallo ?s)
      (assign (phase-timer ?s) 0)
    )
  )

  (:event yellowToRed
    :parameters (?s - semaforo)
    :precondition (and
      (giallo ?s)
      (>= (phase-timer ?s) (giallo-dur ?s))
    )
    :effect (and
      (not (giallo ?s))
      (rosso ?s)
      (assign (phase-timer ?s) 0)
    )
  )

  ; ---------------------------------------------------------------
  ;  PASSAGGI PEDONALI
  ; ---------------------------------------------------------------

  (:process tickPed
    :parameters (?p - passaggio)
    :precondition (and (not (ped-done ?p)))
    :effect (and (increase (ped-timer ?p) #t))
  )

  (:event pedStartCrossing
    :parameters (?p - passaggio)
    :precondition (and
      (not (ped-crossing ?p))
      (not (ped-done    ?p))
      (>= (ped-timer ?p) (ped-start ?p))
    )
    :effect (and (ped-crossing ?p))
  )

  (:event pedEndCrossing
    :parameters (?p - passaggio)
    :precondition (and
      (ped-crossing ?p)
      (>= (ped-timer ?p) (+ (ped-start ?p) (ped-duration ?p)))
    )
    :effect (and
      (not (ped-crossing ?p))
      (ped-done ?p)
    )
  )

  ; ---------------------------------------------------------------
  ;  MACCHINA – processi unificati
  ; ---------------------------------------------------------------

  ; accelera e avanza insieme
  (:process drivingProcess
    :parameters (?c - macchina)
    :precondition (and
      (moving-car ?c)
      (not (decelerating ?c))
    )
    :effect (and
      (increase (current-speed ?c)
        (* #t (acceleration ?c)))
      (increase (moved-distance ?c)
        (* #t (current-speed ?c)))
    )
  )

  ; frena e avanza insieme
  (:process drivingDecelerateProcess
    :parameters (?c - macchina)
    :precondition (and
      (moving-car ?c)
      (decelerating ?c)
      (> (current-speed ?c) 0)
    )
    :effect (and
      (decrease (current-speed ?c)
        (* #t (deceleration ?c)))
      (increase (moved-distance ?c)
        (* #t (current-speed ?c)))
    )
  )

  ; raggiunto speed-limit dell'arco corrente → clamp
  (:event reachedMaxSpeed
    :parameters (?c - macchina ?a - nodo ?b - nodo)
    :precondition (and
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (not (decelerating ?c))
      (>= (current-speed ?c) (speed-limit ?a ?b))
    )
    :effect (and
      (assign (current-speed ?c) (speed-limit ?a ?b))
    )
  )

  ; frena solo se il semaforo davanti è rosso o giallo
  (:event startBrakingAtRed
    :parameters (?c - macchina ?a - nodo ?b - semaforo)
    :precondition (and
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (not (decelerating ?c))
      (not (verde ?b))
      (>= (moved-distance ?c)
          (- (distance ?a ?b) (brake-distance ?c)))
    )
    :effect (and
      (decelerating ?c)
    )
  )

  ; frena se il passaggio pedonale davanti è occupato
  (:event startBrakingAtCrossing
    :parameters (?c - macchina ?a - nodo ?b - passaggio)
    :precondition (and
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (not (decelerating ?c))
      (ped-crossing ?b)
      (>= (moved-distance ?c)
          (- (distance ?a ?b) (brake-distance ?c)))
    )
    :effect (and
      (decelerating ?c)
    )
  )

  ; velocità non va sotto zero
  (:event speedFloor
    :parameters (?c - macchina)
    :precondition (and
      (decelerating ?c)
      (<= (current-speed ?c) 0)
    )
    :effect (and
      (assign (current-speed ?c) 0)
    )
  )

  ; ---------------------------------------------------------------
  ;  MACCHINA – azioni
  ; ---------------------------------------------------------------

  (:action startDriveFromVia
    :parameters (?c - macchina ?a - via ?b - nodo)
    :precondition (and
      (at-car ?c ?a)
      (adjacent ?a ?b)
      (not (moving-car ?c))
      (not (moving-path-car ?c ?a ?b))
    )
    :effect (and
      (not (at-car ?c ?a))
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (not (decelerating ?c))
      (assign (moved-distance ?c) 0)
      (assign (current-speed ?c) 5)
    )
  )

  (:action startDriveFromSemaforo
    :parameters (?c - macchina ?a - semaforo ?b - nodo)
    :precondition (and
      (at-car ?c ?a)
      (adjacent ?a ?b)
      (not (moving-car ?c))
      (not (moving-path-car ?c ?a ?b))
      (verde ?a)
    )
    :effect (and
      (not (at-car ?c ?a))
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (not (decelerating ?c))
      (assign (moved-distance ?c) 0)
      (assign (current-speed ?c) 5)
    )
  )

  (:action startDriveFromPassaggio
    :parameters (?c - macchina ?a - passaggio ?b - nodo)
    :precondition (and
      (at-car ?c ?a)
      (adjacent ?a ?b)
      (not (moving-car ?c))
      (not (moving-path-car ?c ?a ?b))
      (not (ped-crossing ?a))
    )
    :effect (and
      (not (at-car ?c ?a))
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (not (decelerating ?c))
      (assign (moved-distance ?c) 0)
      (assign (current-speed ?c) 5)
    )
  )

  (:event arrivedCar
    :parameters (?c - macchina ?a - nodo ?b - nodo)
    :precondition (and
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (>= (moved-distance ?c) (distance ?a ?b))
    )
    :effect (and
      (at-car ?c ?b)
      (not (moving-car ?c))
      (not (moving-path-car ?c ?a ?b))
      (not (decelerating ?c))
      (assign (current-speed ?c) 0)
    )
  )

  ; la macchina ha frenato fino a speed=0 entro brake-distance dalla destinazione → arriva al nodo
  (:event arrivedCarStopped
    :parameters (?c - macchina ?a - nodo ?b - nodo)
    :precondition (and
      (moving-car ?c)
      (moving-path-car ?c ?a ?b)
      (decelerating ?c)
      (<= (current-speed ?c) 0)
      (>= (moved-distance ?c) (- (distance ?a ?b) (brake-distance ?c)))
    )
    :effect (and
      (at-car ?c ?b)
      (not (moving-car ?c))
      (not (moving-path-car ?c ?a ?b))
      (not (decelerating ?c))
      (assign (current-speed ?c) 0)
      (assign (moved-distance ?c) 0)
    )
  )

)