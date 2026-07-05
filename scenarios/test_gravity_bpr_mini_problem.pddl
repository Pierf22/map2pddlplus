; scenarios/test_gravity_bpr_mini_problem.pddl
; e1=(n1,n2): T=5, maxT=10, capacity=100, peak_flow=1000 -> volume=500, ratio=5.0 -> capped to 2.0
;   t0=10 -> bpr_time = 10*(1+0.15*2^4) = 10*(1+2.4) = 34.0 ; length=200 -> speed=200/34*3.6=21.176...
; e2=(n2,n3): T=10 (=maxT), capacity=1000 -> volume=1000, ratio=1.0 (no cap)
;   t0=5 -> bpr_time = 5*(1+0.15*1) = 5.75 ; length=100 -> speed=100/5.75*3.6=62.609...
(define (problem gravity-bpr-mini)
  (:domain gravity-bpr)
  (:objects n1 n2 n3 - node)
  (:init
    (adjacent n1 n2) (adjacent n2 n3)
    (= (T n1 n2) 5) (= (T n2 n3) 10) (= (maxT) 10) (= (peak-flow) 1000)
    (= (capacity n1 n2) 100) (= (capacity n2 n3) 1000)
    (= (t0 n1 n2) 10) (= (t0 n2 n3) 5)
    (= (length n1 n2) 200) (= (length n2 n3) 100)
    (= (volume n1 n2) 0) (= (volume n2 n3) 0)
    (= (ratio n1 n2) 0) (= (ratio n2 n3) 0)
    (= (bpr-time n1 n2) 0) (= (bpr-time n2 n3) 0)
    (= (speed-kph n1 n2) 0) (= (speed-kph n2 n3) 0)
    (= (clock) 0)
  )
  (:goal (and (speed-done n1 n2) (speed-done n2 n3)))
)
