(define (run-compiler args)
  (command-line (cons "tody" args))
  (command-line-arguments args)
  (load-program "/tody/tody.so"))

(define (run-program path args)
  (command-line (cons "main" args))
  (command-line-arguments args)
  (optimize-level 3)
  (load-program path))

(suppress-greeting #t)

(scheme-start
  (lambda args
    (cond
      ((and (pair? args) (string=? (car args) "run") (pair? (cdr args)))
       (run-program (cadr args) (cddr args)))
      (else (run-compiler args)))
    0))
