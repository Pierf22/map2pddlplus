; scenarios/test_gravity_T_mini_problem.pddl
; Hand-checked: n1 -> n2 -> n3, POI1 sits at n3 (dist-poi1: n3=0, n2=100, n1=250).
; toward is precomputed here exactly like the real generator does.
; dist-scale=400 (the "5-minute walk" characteristic distance, see run_scenario1.py).
; beta is now symmetric: 1+gamma*(2*toward-1) -> 1.5 if toward=1, 0.5 if toward=0
; (deliberately forcing toward-poi1(n2,n3)=0 here, not the distance-derived value,
; specifically to exercise the toward=0 / beta=0.5 branch that the old n1n2=n2n3=1
; fixture never touched).
; Edge (n1,n2): toward=1, d_net=100 (dist(n1))
;   T = 10 / (1+100/400)^1.5 * (1+0.5*(2*1-1)) = 10/(1.25^1.5) * 1.5 = 10.73312629199899
; Edge (n2,n3): toward=0 (test value), d_net=100 (dist(n2), the "away" selection)
;   T = 10 / (1+100/400)^1.5 * (1+0.5*(2*0-1)) = 10/(1.25^1.5) * 0.5 = 3.5777087639996634
(define (problem gravity-T-mini)
  (:domain gravity-T)
  (:objects n1 n2 n3 - node)
  (:init
    (adjacent n1 n2) (adjacent n2 n3)
    (= (dist-poi1 n1) 250) (= (dist-poi1 n2) 100) (= (dist-poi1 n3) 0)
    (= (dist-poi2 n1) 999999) (= (dist-poi2 n2) 999999) (= (dist-poi2 n3) 999999)
    (= (dist-poi3 n1) 999999) (= (dist-poi3 n2) 999999) (= (dist-poi3 n3) 999999)
    (= (weight-poi1) 10) (= (weight-poi2) 0) (= (weight-poi3) 0)
    (= (alpha) 1.5) (= (gamma) 0.5) (= (dist-scale) 400)
    (= (toward-poi1 n1 n2) 1) (= (toward-poi1 n2 n3) 0)
    (= (toward-poi2 n1 n2) 0) (= (toward-poi2 n2 n3) 0)
    (= (toward-poi3 n1 n2) 0) (= (toward-poi3 n2 n3) 0)
    (= (T n1 n2) 0) (= (T n2 n3) 0)
    (= (clock) 0)
  )
  (:goal (and (T-done n1 n2) (T-done n2 n3)))
)
