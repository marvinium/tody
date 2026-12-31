#!chezscheme
(library (prims)
  (export tody_list:cons tody_list:map tody_list:sort_by tody_list:unique
          tody_array:from_list tody_array:to_list tody_array:length tody_array:get tody_array:set
          tody_array:set_owned tody_array:push_owned tody_array:set_out_of_range
          tody_array:push tody_array:generate tody_array:slice tody_array:append tody_array:map tody_array:fold
          tody_string:length tody_string:char_at tody_string:codepoint_at
          tody_string:substring tody_string:search tody_string:matches_at tody_string:concat_all
          tody_string:digits_to_int
          tody_string:to_float tody_string:from_codepoint
          tody_string:show tody_string:is_alpha tody_string:is_digit tody_string:is_space
          tody_string:parse_int_base tody_string:format_float tody_string:graphemes
          tody_math:pow tody_math:sqrt tody_math:floor tody_math:ceil
          tody_math:round tody_math:to_int tody_math:to_float
          tody_math:bit_and tody_math:bit_or tody_math:bit_xor
          tody_math:shift_left tody_math:shift_right tody_math:fmod
          tody_ratio:new tody_ratio:div tody_ratio:from_float tody_ratio:approx
          tody_random:seed
          tody_dict:hash tody_dict:equal tody_dict:popcount tody_dict:build
          tody_file:read tody_file:write tody_file:append tody_file:exists
          tody_file:is_dir tody_file:delete tody_file:mkdir tody_file:list_dir
          tody_file:rename tody_file:copy tody_file:mtime_s tody_file:size
          tody_file:mode tody_file:chmod tody_file:read_bytes tody_file:write_bytes
          tody_port:open tody_port:using tody_port:next_line tody_port:read_line tody_port:read_bytes tody_port:read_all
          tody_port:write tody_port:write_bytes tody_port:flush
          tody_scope:finally
          tody_process:args tody_process:env
          tody_process:run tody_process:pid tody_process:chdir tody_process:run_capture
          tody_time:now_ms tody_time:now_s tody_time:monotonic_ms tody_time:monotonic_us
          tody_time:sleep_ms tody_time:cpu_ms tody_time:to_date tody_time:from_date
          tody_time:local_offset)
  (import (chezscheme) (core) (ffi) (pvec))

  (define (panic msg) (tody:panic "" msg))

  (define (tody_list:cons x xs) (cons x xs))

  (define-syntax define-inline
    (syntax-rules ()
      ((_ (name arg ...) body ...)
       (define-syntax name
         (lambda (x)
           (syntax-case x ()
             ((_ e (... ...))
              #'((lambda (arg ...) body ...) e (... ...)))
             (id (identifier? #'id) #'(lambda (arg ...) body ...))))))))

  (define-inline (tody_list:map xs f)
    (if (null? xs)
        '()
        (let ((head (cons (f (car xs)) '())))
          (let loop ((xs (cdr xs)) (tail head))
            (if (null? xs)
                head
                (let ((p (cons (f (car xs)) '())))
                  (set-cdr! tail p)
                  (loop (cdr xs) p)))))))

  (define (tody_array:from_list xs) (list->pvec xs))
  (define (tody_array:to_list v) (pvec->list v))
  (define-inline (tody_array:length v) (if (flat? v) (flat-count v) (trie-count v)))
  (define-inline (tody_array:get v i) (if (flat? v) (store-ref (flat-store v) i) (trie-ref v i)))
  (define (tody_array:set v i x) (pvec-set v i x))
  (define (tody_array:push v x) (pvec-push v x))
  (define (array-index-panic i n)
    (tody:panic-condition "" (string-append "array.set: index " (number->string i)
                                            " out of range for an array of length " (number->string n))))
  (define (tody_array:set_out_of_range i n) (raise (array-index-panic i n)))
  (define-syntax array-items
    (syntax-rules () ((_ a) (#3%$record-ref a 0))))
  (define (owned-set-slow v i x)
    (if (trie? v)
        (let ((n (trie-count v)))
          (if (and (fixnum? i) (fx>= i 0) (fx< i n))
              (trie-set! v i x)
              (raise (array-index-panic i n))))
        (let ((n (flat-count v)))
          (if (and (fixnum? i) (fx>= i 0) (fx< i n))
              (pvec-set! v i x)
              (raise (array-index-panic i n))))))
  (define-inline (tody_array:set_owned a i x)
    (let ((v (array-items a)))
      (unless (and (live-flat? v) (fixnum? i) (#3%$fxu< i (flat-count v))
                   (store-put-if-fits! (flat-store v) i x))
        (owned-set-slow v i x))
      a))
  (define (tody_array:push_owned a x) (pvec-push! (array-items a) x) a)
  (define-inline (tody_array:generate n f) (pvec-generate n f))
  (define (tody_array:slice v from to) (pvec-slice v from to))
  (define (tody_array:append a b) (pvec-append a b))
  (define-inline (tody_array:map v f) (pvec-map v f))
  (define-inline (tody_array:fold v init f) (pvec-fold v init f))

  (define (tody_list:sort_by xs less) (list-sort less xs))
  (define (tody_list:unique xs)
    (let ((seen (make-hashtable tody_dict:hash tody:eq?)))
      (let loop ((xs xs) (acc '()))
        (cond ((null? xs) (reverse acc))
              ((hashtable-contains? seen (car xs)) (loop (cdr xs) acc))
              (else (hashtable-set! seen (car xs) #t) (loop (cdr xs) (cons (car xs) acc)))))))

  (define (tody_string:length s) (string-length s))
  (define ascii-strings
    (let ((v (make-vector 128)))
      (do ((i 0 (fx+ i 1))) ((fx= i 128) v)
        (vector-set! v i (string (integer->char i))))))
  (define (char->string c)
    (let ((n (char->integer c)))
      (if (fx< n 128) (vector-ref ascii-strings n) (string c))))

  (define (tody_string:char_at s i) (char->string (string-ref s i)))
  (define (tody_string:codepoint_at s i) (char->integer (string-ref s i)))
  (define (tody_string:substring s start end) (substring s start end))

  (define (tody_string:matches_at s sub at)
    (let ((n (string-length s)) (m (string-length sub)))
      (and (fx>= at 0)
           (fx<= (fx+ at m) n)
           (let loop ((j 0))
             (or (fx= j m)
                 (and (char=? (string-ref s (fx+ at j)) (string-ref sub j))
                      (loop (fx+ j 1))))))))

  (define (tody_string:search s sub from)
    (let ((n (string-length s)) (m (string-length sub)))
      (define (matches-at? i)
        (let loop ((j 0))
          (or (fx= j m)
              (and (char=? (string-ref s (fx+ i j)) (string-ref sub j))
                   (loop (fx+ j 1))))))
      (let loop ((i from))
        (cond ((fx> (fx+ i m) n) -1)
              ((matches-at? i) i)
              (else (loop (fx+ i 1)))))))

  (define (tody_string:concat_all parts)
    (let ((p (open-output-string)))
      (for-each (lambda (s) (put-string p s)) parts)
      (get-output-string p)))

  (define (tody_string:digits_to_int s)
    (let* ((n (string-length s))
           (signed (and (fx> n 0) (memv (string-ref s 0) '(#\+ #\-))))
           (start (if signed 1 0)))
      (if (fx> (fx- n start) 18)
          (string->number s 10)
          (let loop ((i start) (acc 0))
            (if (fx= i n)
                (if (and signed (char=? (string-ref s 0) #\-)) (fx- 0 acc) acc)
                (loop (fx+ i 1) (fx+ (fx* acc 10) (fx- (char->integer (string-ref s i)) 48))))))))

  (define (tody_string:to_float s)
    (let ((v (string->number s 10)))
      (if (flonum? v) v (inexact v))))

  (define (tody_string:from_codepoint cp) (char->string (integer->char cp)))

  (define (tody_string:show v) (tody:show v))

  (define (first-char-is? pred s)
    (and (fx> (string-length s) 0) (pred (string-ref s 0))))
  (define (tody_string:is_alpha s) (first-char-is? char-alphabetic? s))
  (define (tody_string:is_digit s) (first-char-is? char-numeric? s))
  (define (tody_string:is_space s) (first-char-is? char-whitespace? s))

  (define (digit-value c)
    (cond ((char<=? #\0 c #\9) (fx- (char->integer c) 48))
          ((char<=? #\a c #\z) (fx+ 10 (fx- (char->integer c) 97)))
          ((char<=? #\A c #\Z) (fx+ 10 (fx- (char->integer c) 65)))
          (else 99)))

  (define (tody_string:parse_int_base s base)
    (let* ((n (string-length s))
           (start (if (and (fx> n 0) (memv (string-ref s 0) '(#\- #\+))) 1 0)))
      (define (digits-ok? i)
        (or (fx= i n)
            (and (fx< (digit-value (string-ref s i)) base) (digits-ok? (fx+ i 1)))))
      (if (and (fx< start n) (digits-ok? start))
          (vector #t (string->number s base))
          (vector #f 0))))

  (define (tody_string:format_float x digits)
    (if (or (nan? x) (infinite? x))
        (tody:show x)
        (let* ((scaled (round (* (exact x) (expt 10 digits))))
               (text (number->string (abs scaled)))
               (padded (if (<= (string-length text) digits)
                           (string-append (make-string (fx- (fx+ digits 1) (string-length text)) #\0) text)
                           text))
               (cut (fx- (string-length padded) digits))
               (sign (if (or (< scaled 0) (and (eqv? scaled 0) (fl< x 0.0))) "-" "")))
          (if (fx= digits 0)
              (string-append sign padded)
              (string-append sign (substring padded 0 cut) "." (substring padded cut (string-length padded)))))))

  (define (tody_string:graphemes s)
    (let ((n (string-length s)))
      (let loop ((i 0) (acc '()))
        (if (fx= i n)
            (reverse acc)
            (let ((j (fx+ i (string-grapheme-span s i))))
              (loop j (cons (substring s i j) acc)))))))

  (define (tody_math:pow base exp) (flexpt base exp))
  (define (tody_math:sqrt x) (flsqrt x))

  (define (finite-or-panic x who)
    (when (or (nan? x) (infinite? x))
      (panic (string-append who ": argument is not finite: " (tody:show x)))))

  (define (tody_math:floor x)
    (finite-or-panic x "math.floor")
    (exact (flfloor x)))
  (define (tody_math:ceil x)
    (finite-or-panic x "math.ceil")
    (exact (flceiling x)))
  (define (tody_math:round x)
    (finite-or-panic x "math.round")
    (let ((t (fltruncate x)))
      (exact (if (fl>= (flabs (fl- x t)) 0.5)
                 (fl+ t (if (fl< x 0.0) -1.0 1.0))
                 t))))
  (define (tody_math:to_int x)
    (finite-or-panic x "math.to_int")
    (exact (fltruncate x)))
  (define (tody_math:to_float n) (inexact n))

  (define (tody_math:bit_and a b) (bitwise-and a b))
  (define (tody_math:bit_or a b) (bitwise-ior a b))
  (define (tody_math:bit_xor a b) (bitwise-xor a b))
  (define (tody_math:shift_left n bits) (bitwise-arithmetic-shift n bits))
  (define (tody_math:shift_right n bits) (bitwise-arithmetic-shift n (- bits)))

  (define (tody_math:fmod a b)
    (cond ((or (nan? a) (nan? b) (infinite? a) (fl= b 0.0)) +nan.0)
          ((infinite? b) a)
          (else
           (let* ((ea (exact a)) (eb (exact b))
                  (r (- ea (* eb (truncate (/ ea eb))))))
             (if (eqv? r 0)
                 (if (fl< a 0.0) -0.0 0.0)
                 (inexact r))))))

  (define (tody_ratio:new n d)
    (when (eqv? d 0) (panic "ratio.new: zero denominator"))
    (/ n d))
  (define (tody_ratio:div a b)
    (when (eqv? b 0) (panic "ratio.div: division by zero"))
    (/ a b))
  (define (tody_ratio:from_float f)
    (finite-or-panic f "ratio.from_float")
    (exact f))
  (define (tody_ratio:approx f eps)
    (finite-or-panic f "ratio.approx")
    (finite-or-panic eps "ratio.approx")
    (rationalize (exact f) (abs (exact eps))))

  (define (tody_random:seed n) (random-seed (+ 1 (mod n (- (expt 2 32) 1)))))

  (define hash-mask (- (expt 2 60) 1))
  (define (tody_dict:hash v) (fxand (tody:hash v) hash-mask))
  (define (tody_dict:equal a b) (tody:eq? a b))
  (define (tody_dict:popcount n) (fxpopcount32 n))

  (define (tody_dict:build pairs mk-bitmap mk-collision)
    (define size 0)
    (define (last-of entries) (let loop ((es entries)) (if (null? (cdr es)) (cdar es) (loop (cdr es)))))
    (define (same-key? entries)
      (let ((k (vector-ref (cdar entries) 0)))
        (for-all (lambda (e) (tody_dict:equal (vector-ref (cdr e) 0) k)) (cdr entries))))
    (define (collision entries)
      (let loop ((es (reverse entries)) (kept '()))
        (cond
          ((null? es) (set! size (fx+ size (length kept))) (mk-collision (caar entries) kept))
          ((exists (lambda (kv) (tody_dict:equal (vector-ref kv 0) (vector-ref (cdar es) 0))) kept)
           (loop (cdr es) kept))
          (else (loop (cdr es) (cons (cdar es) kept))))))
    (define (node entries shift)
      (if (fx>= shift 60)
          (collision entries)
          (let ((buckets (make-vector 32 '())))
            (for-each (lambda (e)
                        (let ((f (fxand (fxsrl (car e) shift) 31)))
                          (vector-set! buckets f (cons e (vector-ref buckets f)))))
                      entries)
            (let loop ((f 31) (dmask 0) (data '()) (nmask 0) (kids '()))
              (if (fx< f 0)
                  (mk-bitmap (apply stencil-vector dmask data) (apply stencil-vector nmask kids))
                  (let ((b (reverse (vector-ref buckets f))) (bit (fxsll 1 f)))
                    (cond
                      ((null? b) (loop (fx- f 1) dmask data nmask kids))
                      ((same-key? b)
                       (set! size (fx+ size 1))
                       (loop (fx- f 1) (fxior dmask bit) (cons (last-of b) data) nmask kids))
                      (else (loop (fx- f 1) dmask data (fxior nmask bit)
                                  (cons (node b (fx+ shift 5)) kids))))))))))
    (let ((root (node (map (lambda (kv) (cons (tody_dict:hash (vector-ref kv 0)) kv)) pairs) 0)))
      (vector root size)))

  (define (attempt thunk)
    (guard (e (#t (condition->text e)))
      (thunk)
      ""))

  (define (attempt-value thunk fallback)
    (guard (e (#t (vector (condition->text e) fallback)))
      (vector "" (thunk))))

  (define (flush-out) (tody:flush (current-output-port)))
  (define (flush-all)
    (flush-out)
    (tody:flush (current-error-port)))

  (define utf8 (make-transcoder (utf-8-codec) (eol-style none)
                                (error-handling-mode replace)))

  (define (close-even-if-the-flush-fails port)
    (guard (e (#t (close-discarding-the-buffer port) (raise e)))
      (close-port port)))

  (define (close-discarding-the-buffer port)
    (guard (e (#t (void)))
      (when (output-port? port) (clear-output-port port))
      (close-port port)))

  (define (with-port port body)
    (dynamic-wind (lambda () #f)
                  (lambda () (body port))
                  (lambda () (close-even-if-the-flush-fails port))))

  (define (tody_file:read path)
    (attempt-value
      (lambda ()
        (with-port (open-file-input-port path (file-options) (buffer-mode block) utf8)
          (lambda (p)
            (let ((s (get-string-all p)))
              (if (eof-object? s) "" s)))))
      ""))

  (define (write-with options path content)
    (attempt
      (lambda ()
        (with-port (open-file-output-port path options (buffer-mode block) utf8)
          (lambda (p) (put-string p content))))))

  (define (tody_file:write path content)
    (write-with (file-options no-fail) path content))
  (define (tody_file:append path content)
    (write-with (file-options no-fail no-truncate append) path content))

  (define (tody_file:read_bytes path)
    (attempt-value
      (lambda ()
        (with-port (open-file-input-port path (file-options) (buffer-mode block))
          (lambda (p)
            (let ((bv (get-bytevector-all p))) (if (eof-object? bv) (make-bytevector 0) bv)))))
      (make-bytevector 0)))

  (define (tody_file:write_bytes path bv)
    (attempt
      (lambda ()
        (with-port (open-file-output-port path (file-options no-fail) (buffer-mode block))
          (lambda (p) (put-bytevector p bv))))))

  (define (tody_port:open path mode)
    (attempt-value
      (lambda ()
        (vector (case mode
                  ((0) (open-file-input-port path (file-options) (buffer-mode block)))
                  ((1) (open-file-output-port path (file-options no-fail) (buffer-mode block)))
                  (else (open-file-output-port path (file-options no-fail no-truncate append) (buffer-mode block))))
                path))
      #f))

  (define (tody_scope:finally body cleanup) (dynamic-wind (lambda () #f) body cleanup))

  (define (tody_port:using h thunk)
    (define failed #f)
    (define (close) (close-even-if-the-flush-fails (vector-ref h 0)))
    (dynamic-wind
      (lambda () #f)
      (lambda ()
        (with-exception-handler
          (lambda (e) (set! failed #t) (raise-continuable e))
          thunk))
      (lambda ()
        (if failed
            (guard (e (#t (void))) (close))
            (naming-path h close)))))

  (define (port-of h who)
    (let ((port (vector-ref h 0)))
      (if (port-closed? port)
          (panic (string-append "file." who " is closed"))
          port)))

  (define (naming-path h thunk)
    (guard (e ((tody:panic? e) (raise e))
              (#t (panic (string-append (vector-ref h 1) ": " (condition->text e)))))
      (thunk)))

  (define (io-step h who thunk)
    (naming-path h (lambda () (thunk (port-of h who)))))

  (define (next-line port)
    (let-values (((out take) (open-bytevector-output-port)))
      (let loop ((any #f))
        (let ((b (get-u8 port)))
          (cond ((eof-object? b) (if any (vector #t (decode (take))) no-line))
                ((fx= b 10) (vector #t (decode (take))))
                (else (put-u8 out b) (loop #t)))))))

  (define no-line (vector #f ""))

  (define (tody_port:read_line h) (io-step h "Reader" next-line))
  (define (tody_port:next_line h)
    (attempt-value (lambda () (next-line (vector-ref h 0))) no-line))

  (define (decode bv) (bytevector->string bv utf8))

  (define (tody_port:read_bytes h n)
    (io-step h "Reader"
      (lambda (port)
        (if (<= n 0)
            (make-bytevector 0)
            (let ((bv (get-bytevector-n port n))) (if (eof-object? bv) (make-bytevector 0) bv))))))

  (define (tody_port:read_all h)
    (io-step h "Reader"
      (lambda (port) (let ((bv (get-bytevector-all port))) (if (eof-object? bv) "" (decode bv))))))

  (define (tody_port:write_bytes h bv) (io-step h "Writer" (lambda (port) (put-bytevector port bv))))
  (define (tody_port:write h s) (io-step h "Writer" (lambda (port) (put-bytevector port (string->utf8 s)))))
  (define (tody_port:flush h) (io-step h "Writer" (lambda (port) (flush-output-port port))))

  (define (tody_file:exists path) (file-exists? path))
  (define (tody_file:is_dir path) (file-directory? path))

  (define (tody_file:delete path)
    (attempt
      (lambda ()
        (if (file-directory? path #f)
            (delete-directory path #t)
            (delete-file path #t)))))

  (define (path-prefixes path)
    (let loop ((i 0) (acc '()))
      (cond ((fx= i (string-length path))
             (reverse (cons path acc)))
            ((and (char=? (string-ref path i) #\/) (fx> i 0))
             (loop (fx+ i 1) (cons (substring path 0 i) acc)))
            (else (loop (fx+ i 1) acc)))))

  (define (tody_file:mkdir path)
    (attempt
      (lambda ()
        (for-each (lambda (dir)
                    (unless (or (string=? dir "") (file-directory? dir))
                      (mkdir dir)))
                  (path-prefixes path)))))

  (define (tody_file:list_dir path)
    (attempt-value (lambda () (directory-list path)) '()))

  (define (tody_file:rename from to)
    (attempt (lambda () (rename-file from to))))

  (define (tody_file:copy from to)
    (attempt
      (lambda ()
        (with-port (open-file-input-port from (file-options) (buffer-mode block))
          (lambda (in)
            (let ((data (get-bytevector-all in)))
              (with-port (open-file-output-port to (file-options no-fail) (buffer-mode block))
                (lambda (out)
                  (unless (eof-object? data) (put-bytevector out data))))))))))

  (define (tody_file:mtime_s path)
    (attempt-value (lambda () (time-second (file-modification-time path))) 0))

  (define (tody_file:size path)
    (if (file-directory? path)
        (vector "Is a directory" 0)
        (attempt-value
          (lambda ()
            (with-port (open-file-input-port path (file-options) (buffer-mode none))
              file-length))
          0)))

  (define (tody_file:mode path)
    (attempt-value (lambda () (get-mode path)) 0))

  (define (tody_file:chmod path mode)
    (attempt (lambda () (chmod path mode))))

  (define (tody_process:args) (command-line-arguments))

  (define (tody_process:env name)
    (let ((v (getenv name)))
      (if v (vector #t v) (vector #f ""))))

  (define (tody_process:run cmd)
    (flush-all)
    (let ((result (if (foreign-entry? "tody_run") (run-passing-sigterm-on cmd) (attempt-value (lambda () (system cmd)) 0))))
      (stop-if-signalled)
      result))

  (define (run-passing-sigterm-on cmd)
    (let* ((code (make-bytevector 4 0))
           (err ((foreign-procedure "tody_run" (string u8*) string) cmd code)))
      (vector (or err "") (bytevector-s32-native-ref code 0))))

  (define (stop-if-signalled) (($primitive $event)))

  (define no-child 0)
  (define child-starting -1)

  (define (watch-child! pid)
    (when (foreign-entry? "tody_watch_child")
      ((foreign-procedure "tody_watch_child" (int) void) pid)))

  (define (child-ended-after-sigterm?)
    (and (foreign-entry? "tody_child_ended_after_term")
         ((foreign-procedure "tody_child_ended_after_term" () boolean))))

  (define (wait-until-child-ends)
    (when (and (foreign-entry? "tody_wait_was_interrupted")
               ((foreign-procedure "tody_wait_was_interrupted" () boolean)))
      (stop-if-signalled)
      (wait-until-child-ends)))

  (define (tody_process:pid) (get-process-id))

  (define (tody_process:chdir path)
    (attempt (lambda () (current-directory path))))

  (define POLLIN 1)
  (define POLLOUT 4)
  (define pollfd-bytes 8)
  (define child-check-ms 100)
  (define c-poll #f)

  (define (wait-until-ready ports)
    (unless c-poll
      (set! c-poll (tody_ffi:resolve "c" "poll" (lambda () (foreign-procedure "poll" (u8* unsigned-long int) int)))))
    (let* ((n (length ports)) (fds (make-bytevector (fx* n pollfd-bytes) 0)))
      (for-each
        (lambda (port at)
          (bytevector-s32-native-set! fds at (port-file-descriptor port))
          (bytevector-s16-native-set! fds (fx+ at 4) (if (input-port? port) POLLIN POLLOUT)))
        ports (iota-by pollfd-bytes n))
      (when (fx= (c-poll fds n child-check-ms) -1) (stop-if-signalled))
      (fold-right
        (lambda (port at ready)
          (if (fx= (bytevector-s16-native-ref fds (fx+ at 6)) 0) ready (cons port ready)))
        '() ports (iota-by pollfd-bytes n))))

  (define (iota-by step n) (map (lambda (i) (fx* i step)) (iota n)))

  (define pipe-chunk-bytes 65536)

  (define (read-chunk port buffer)
    (let ((n (get-bytevector-some! port buffer 0 pipe-chunk-bytes)))
      (if (eof-object? n)
          (begin (close-port port) #f)
          (let ((chunk (make-bytevector n)))
            (bytevector-copy! buffer 0 chunk 0 n)
            chunk))))

  (define (write-some port bv from)
    (guard (e (#t (bytevector-length bv)))
      (fx+ from (put-bytevector-some port bv from))))

  (define (exchange to-stdin input from-stdout from-stderr)
    (define buffer (make-bytevector pipe-chunk-bytes))
    (define size (bytevector-length input))
    (define (close-when-sent! sent)
      (when (fx= sent size) (guard (e (#t (void))) (close-port to-stdin))))
    (set-port-nonblocking! to-stdin #t)
    (close-when-sent! 0)
    (let loop ((sent 0) (outs '()) (errs '()))
      (let ((open (remp port-closed? (list to-stdin from-stdout from-stderr))))
        (if (or (null? open) (child-ended-after-sigterm?))
            (values outs errs)
            (let* ((ready (wait-until-ready open))
                   (collect (lambda (port chunks)
                              (let ((chunk (and (memq port ready) (read-chunk port buffer))))
                                (if chunk (cons chunk chunks) chunks))))
                   (sent (if (memq to-stdin ready)
                             (let ((sent (write-some to-stdin input sent)))
                               (close-when-sent! sent)
                               sent)
                             sent)))
              (loop sent (collect from-stdout outs) (collect from-stderr errs)))))))

  (define (run-child cmd input)
    (let-values (((pid outs errs)
                  (dynamic-wind
                    (lambda () (watch-child! child-starting))
                    (lambda ()
                      (stop-if-signalled)
                      (let-values (((to-stdin from-stdout from-stderr pid) (open-process-ports cmd (buffer-mode none))))
                        (watch-child! pid)
                        (let-values (((outs errs) (exchange to-stdin input from-stdout from-stderr)))
                          (wait-until-child-ends)
                          (values pid outs errs))))
                    (lambda () (watch-child! no-child)))))
      (values (wait-status pid) outs errs)))

  (define (without-reaping-by-collections thunk)
    (parameterize ((collect-request-handler void)) (thunk)))

  (define EINTR 4)
  (define c-waitpid #f)

  (define (wait-status pid)
    (unless c-waitpid
      (set! c-waitpid (tody_ffi:resolve "c" "waitpid" (lambda () (foreign-procedure "waitpid" (int u8* int) int)))))
    (let ((status (make-bytevector 4 0)))
      (let wait ()
        (when (eqv? (vector-ref (tody_ffi:with-errno (lambda () (c-waitpid pid status 0))) 1) EINTR)
          (stop-if-signalled)
          (wait)))
      (bytevector-s32-native-ref status 0)))

  (define (text chunks) (decode (tody_bytes:join (reverse chunks))))

  (define (tody_process:run_capture cmd input)
    (flush-all)
    (attempt-value
      (lambda ()
        (let-values (((status outs errs) (without-reaping-by-collections (lambda () (run-child cmd (string->utf8 input))))))
          (vector status (text outs) (text errs))))
      (vector 0 "" "")))

  (define (time->ms t)
    (+ (* (time-second t) 1000) (quotient (time-nanosecond t) 1000000)))

  (define (tody_time:now_ms) (time->ms (current-time 'time-utc)))
  (define (tody_time:now_s) (time-second (current-time 'time-utc)))
  (define (tody_time:monotonic_ms) (time->ms (current-time 'time-monotonic)))
  (define (tody_time:monotonic_us)
    (let ((t (current-time 'time-monotonic)))
      (+ (* (time-second t) 1000000) (quotient (time-nanosecond t) 1000))))

  (define (tody_time:sleep_ms ms)
    (when (> ms 0)
      (flush-out)
      (let ((deadline (+ (tody_time:monotonic_ms) ms)))
        (let wait ((left ms))
          (when (> left 0)
            (sleep (make-time 'time-duration (* (remainder left 1000) 1000000) (quotient left 1000)))
            (wait (- deadline (tody_time:monotonic_ms))))))))

  (define (tody_time:cpu_ms)
    (let ((t (cpu-time))) (if (time? t) (time->ms t) t)))

  (define (tody_time:to_date unix-s offset-s)
    (let ((d (guard (e (#t (panic (string-append "time.to_date: " (condition->text e)))))
               (time-utc->date (make-time 'time-utc 0 unix-s) offset-s))))
      (vector (date-year d) (date-month d) (date-day d) (date-hour d)
              (date-minute d) (date-second d) (date-week-day d) (date-year-day d))))

  (define (tody_time:from_date year month day hour minute second offset-s)
    (guard (e (#t (panic (string-append "time.from_date: " (condition->text e)))))
      (time-second (date->time-utc (make-date 0 second minute hour day month year offset-s)))))

  (define (tody_time:local_offset) (date-zone-offset (current-date))))
