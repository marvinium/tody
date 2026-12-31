#!chezscheme
(library (ffi)
  (export tody_ffi:resolve tody_ffi:c-frame tody_ffi:in-c-frame? tody_ffi:int tody_ffi:cb-int tody_ffi:int32 tody_ffi:cb-int32 tody_ffi:cstr
          tody_ffi:lock tody_ffi:unlock tody_ffi:from-cstr
          tody_bytes:new tody_bytes:length tody_bytes:get tody_bytes:set
          tody_bytes:from_string tody_bytes:to_string
          tody_bytes:from_list tody_bytes:to_list
          tody_bytes:slice tody_bytes:concat tody_bytes:join
          tody_bytes:equal tody_bytes:compare tody_bytes:index_of
          tody_bytes:fill tody_bytes:copy tody_bytes:blit
          tody_bytes:read_u8 tody_bytes:read_u16 tody_bytes:read_u32 tody_bytes:read_u64
          tody_bytes:read_i16 tody_bytes:read_i32 tody_bytes:read_i64
          tody_bytes:read_u16_be tody_bytes:read_u32_be tody_bytes:read_u64_be
          tody_bytes:read_i16_be tody_bytes:read_i32_be tody_bytes:read_i64_be
          tody_bytes:read_f32 tody_bytes:read_f64 tody_bytes:read_f32_be tody_bytes:read_f64_be
          tody_bytes:write_u8 tody_bytes:write_u16 tody_bytes:write_u32 tody_bytes:write_u64
          tody_bytes:write_i16 tody_bytes:write_i32 tody_bytes:write_i64
          tody_bytes:write_u16_be tody_bytes:write_u32_be tody_bytes:write_u64_be
          tody_bytes:write_i16_be tody_bytes:write_i32_be tody_bytes:write_i64_be
          tody_bytes:write_f32 tody_bytes:write_f64 tody_bytes:write_f32_be tody_bytes:write_f64_be
          tody_bytes:read_ptr tody_bytes:write_ptr
          tody_bytes:from_ptr tody_bytes:to_ptr tody_bytes:ptr_string
          tody_ffi:with-errno tody_sys:realpath)
  (import (chezscheme) (core))

  (define (panic msg) (tody:panic "" msg))

  (define loaded (make-hashtable string-hash string=?))

  (define (suffix? s suf)
    (let ((n (string-length s)) (k (string-length suf)))
      (and (>= n k) (string=? (substring s (- n k) n) suf))))

  (define (prefix? s pre)
    (let ((n (string-length s)) (k (string-length pre)))
      (and (>= n k) (string=? (substring s 0 k) pre))))

  (define macos? (suffix? (symbol->string (machine-type)) "osx"))
  (define libc-linked-in? (memq (machine-type) '(pb tpb pb32l tpb32l)))

  (define (literal-name? lib)
    (let loop ((i 0))
      (and (< i (string-length lib))
           (or (memv (string-ref lib i) '(#\. #\/))
               (loop (+ i 1))))))

  (define (split-path s)
    (let loop ((i 0) (start 0) (acc '()))
      (cond
        ((= i (string-length s))
         (reverse (if (> i start) (cons (substring s start i) acc) acc)))
        ((char=? (string-ref s i) #\:)
         (loop (+ i 1) (+ i 1) (if (> i start) (cons (substring s start i) acc) acc)))
        (else (loop (+ i 1) start acc)))))

  (define (env-dirs var) (let ((v (getenv var))) (if v (split-path v) '())))

  (define linux-lib-dirs
    '("/usr/local/lib" "/usr/lib" "/lib" "/usr/lib64" "/lib64"
      "/usr/lib/aarch64-linux-gnu" "/lib/aarch64-linux-gnu"
      "/usr/lib/x86_64-linux-gnu" "/lib/x86_64-linux-gnu"))

  (define (versioned-in dir base)
    (let ((pre (string-append base ".")))
      (guard (c (#t '()))
        (map (lambda (f) (string-append dir "/" f))
             (sort string>? (filter (lambda (f) (prefix? f pre)) (directory-list dir)))))))

  (define (short-candidates name)
    (if macos?
        (let ((file (string-append "lib" name ".dylib")))
          (cons file
                (map (lambda (d) (string-append d "/" file))
                     (append (env-dirs "DYLD_LIBRARY_PATH")
                             (list "/opt/homebrew/lib"
                                   (string-append "/opt/homebrew/opt/" name "/lib")
                                   (string-append "/opt/homebrew/opt/lib" name "/lib")
                                   "/usr/local/lib")))))
        (let ((base (string-append "lib" name ".so")))
          (cons base
                (apply append
                       (map (lambda (d) (versioned-in d base))
                            (append (env-dirs "LD_LIBRARY_PATH") linux-lib-dirs)))))))

  (define (try-load file)
    (guard (c (#t #f)) (load-shared-object file) #t))

  (define (load-lib! lib)
    (unless (hashtable-ref loaded lib #f)
      (cond
        ((string=? lib "c")
         (unless libc-linked-in?
           (for-each load-required! (if macos? '("/usr/lib/libSystem.B.dylib") '("libc.so.6" "libm.so.6")))))
        ((literal-name? lib) (load-required! lib))
        ((exists try-load (short-candidates lib)) (void))
        (else (panic (string-append "cannot load shared library \"" lib "\": not found on this system"))))
      (hashtable-set! loaded lib #t)))

  (define (load-required! file)
    (guard (c (#t (panic (string-append "cannot load shared library \"" file "\": "
                                        (condition-text c)))))
      (load-shared-object file)))

  (define (condition-text c)
    (let ((strs (if (irritants-condition? c)
                    (filter string? (condition-irritants c))
                    '())))
      (if (pair? strs)
          (list-ref strs (- (length strs) 1))
          (condition-format c))))

  (define (condition-format c)
    (if (message-condition? c)
        (let ((m (condition-message c))
              (irr (if (irritants-condition? c) (condition-irritants c) '())))
          (guard (e (#t m)) (apply format m irr)))
        "unknown error"))

  (define (tody_ffi:resolve lib sym thunk)
    (load-lib! "c")
    (load-lib! lib)
    (guard (c (#t (panic (string-append "extern '" sym "': symbol not found in \"" lib "\""))))
      (thunk)))

  (define int64-min (- (expt 2 63)))
  (define int64-max (- (expt 2 63) 1))

  (define (tody_ffi:int x sym)
    (if (or (fixnum? x) (<= int64-min x int64-max))
        x
        (panic (string-append "extern '" sym "': Int argument "
                              (number->string x) " does not fit in 64 bits"))))

  (define (tody_ffi:cb-int x)
    (if (or (fixnum? x) (<= int64-min x int64-max))
        x
        (panic (string-append "extern callback returned Int " (number->string x)
                              ", which does not fit in 64 bits"))))

  (define (tody_ffi:int32 x sym)
    (if (<= -2147483648 x 2147483647)
        x
        (panic (string-append "extern '" sym "': CInt argument "
                              (number->string x) " does not fit in 32 bits"))))

  (define (tody_ffi:cb-int32 x)
    (if (<= -2147483648 x 2147483647)
        x
        (panic (string-append "extern callback returned CInt " (number->string x)
                              ", which does not fit in 32 bits"))))

  (define c-frames 0)
  (define (tody_ffi:c-frame thunk)
    (set! c-frames (fx+ c-frames 1))
    (let ((r (thunk)))
      (set! c-frames (fx- c-frames 1))
      r))
  (define (tody_ffi:in-c-frame?) (fx> c-frames 0))

  (define (tody_ffi:lock x) (lock-object x) x)
  (define (tody_ffi:unlock x) (unlock-object x))

  (define (tody_ffi:cstr s)
    (let* ((u (string->utf8 s))
           (n (bytevector-length u))
           (b (make-immobile-bytevector (+ n 1) 0)))
      (bytevector-copy! u 0 b 0 n)
      b))

  (define c-strlen #f)
  (define c-memcpy-in #f)
  (define c-memcpy-out #f)
  (define (libc!)
    (unless c-memcpy-out
      (load-lib! "c")
      (set! c-strlen (foreign-procedure "strlen" (void*) size_t))
      (set! c-memcpy-in (foreign-procedure "memcpy" (u8* void* size_t) void*))
      (set! c-memcpy-out (foreign-procedure "memcpy" (void* u8* size_t) void*))))

  (define (copy-in p n)
    (libc!)
    (let ((b (make-bytevector n)))
      (when (> n 0) (c-memcpy-in b p n))
      b))

  (define (tody_ffi:from-cstr p)
    (if (eqv? p 0)
        ""
        (begin (libc!) (utf8->string (copy-in p (c-strlen p))))))

  (define (check-index who b i n)
    (unless (and (fixnum? i) (fx>= i 0) (<= (+ i n) (bytevector-length b)))
      (panic (string-append "bytes." who ": offset " (number->string i)
                            " out of range for " (number->string n) " byte(s) in a buffer of length "
                            (number->string (bytevector-length b))))))

  (define (check-value who v lo hi)
    (unless (and (exact? v) (integer? v) (<= lo v hi))
      (panic (string-append "bytes." who ": value " (number->string v) " out of range ["
                            (number->string lo) ", " (number->string hi) "]"))))

  (define (tody_bytes:new n)
    (unless (and (fixnum? n) (fx>= n 0))
      (panic (string-append "bytes.new: negative length " (number->string n))))
    (make-bytevector n 0))
  (define (tody_bytes:length b) (bytevector-length b))
  (define (checked-get b i)
    (check-index "get" b i 1)
    (bytevector-u8-ref b i))
  (define (checked-set b i v)
    (check-index "set" b i 1)
    (check-value "set" v 0 255)
    (bytevector-u8-set! b i v))
  (define-syntax define-inline
    (syntax-rules ()
      ((_ (name arg ...) body ...)
       (define-syntax name
         (lambda (x)
           (syntax-case x ()
             ((_ e (... ...))
              #'((lambda (arg ...) body ...) e (... ...)))
             (id (identifier? #'id) #'(lambda (arg ...) body ...))))))))
  (define-inline (tody_bytes:get b i)
    (if (and (fixnum? i) (fx>= i 0) (fx< i (bytevector-length b)))
        (bytevector-u8-ref b i)
        (checked-get b i)))
  (define-inline (tody_bytes:set b i v)
    (if (and (fixnum? i) (fx>= i 0) (fx< i (bytevector-length b)) (fixnum? v) (fx>= v 0) (fx<= v 255))
        (bytevector-u8-set! b i v)
        (checked-set b i v)))

  (define (tody_bytes:from_string s) (string->utf8 s))
  (define (tody_bytes:to_string b) (utf8->string b))

  (define (tody_bytes:from_list xs)
    (for-each (lambda (v) (check-value "from_list" v 0 255)) xs)
    (u8-list->bytevector xs))
  (define (tody_bytes:to_list b) (bytevector->u8-list b))

  (define (tody_bytes:slice b start end)
    (let* ((n (bytevector-length b))
           (s (max 0 (min start n)))
           (e (max s (min end n)))
           (r (make-bytevector (- e s))))
      (bytevector-copy! b s r 0 (- e s))
      r))

  (define (tody_bytes:concat a b)
    (let ((r (make-bytevector (+ (bytevector-length a) (bytevector-length b)))))
      (bytevector-copy! a 0 r 0 (bytevector-length a))
      (bytevector-copy! b 0 r (bytevector-length a) (bytevector-length b))
      r))

  (define (tody_bytes:join parts)
    (let ((r (make-bytevector (fold-left (lambda (n b) (+ n (bytevector-length b))) 0 parts))))
      (let loop ((ps parts) (off 0))
        (if (null? ps)
            r
            (let ((n (bytevector-length (car ps))))
              (bytevector-copy! (car ps) 0 r off n)
              (loop (cdr ps) (+ off n)))))))

  (define (tody_bytes:equal a b) (bytevector=? a b))

  (define (tody_bytes:compare a b)
    (let ((na (bytevector-length a)) (nb (bytevector-length b)))
      (let loop ((i 0))
        (cond ((and (= i na) (= i nb)) 0)
              ((= i na) -1)
              ((= i nb) 1)
              (else (let ((x (bytevector-u8-ref a i)) (y (bytevector-u8-ref b i)))
                      (cond ((< x y) -1) ((> x y) 1) (else (loop (+ i 1))))))))))

  (define (tody_bytes:index_of b byte from)
    (let ((n (bytevector-length b)))
      (let loop ((i (max 0 from)))
        (cond ((>= i n) -1)
              ((fx= (bytevector-u8-ref b i) byte) i)
              (else (loop (fx+ i 1)))))))

  (define (tody_bytes:fill b v start end)
    (check-value "fill" v 0 255)
    (let* ((n (bytevector-length b))
           (s (max 0 (min start n)))
           (e (max s (min end n))))
      (do ((i s (fx+ i 1))) ((fx>= i e)) (bytevector-u8-set! b i v))))

  (define (tody_bytes:copy b) (bytevector-copy b))

  (define (tody_bytes:blit src src-off dst dst-off n)
    (check-index "blit" src src-off n)
    (check-index "blit" dst dst-off n)
    (bytevector-copy! src src-off dst dst-off n))

  (define-syntax define-reader
    (syntax-rules ()
      ((_ name who size ref) (define (name b i) (check-index who b i size) (ref b i)))))
  (define-syntax define-writer
    (syntax-rules ()
      ((_ name who size lo hi set) (define (name b i v)
                                     (check-index who b i size)
                                     (check-value who v lo hi)
                                     (set b i v)))))

  (define-syntax define-float-writer
    (syntax-rules ()
      ((_ name who size set) (define (name b i v) (check-index who b i size) (set b i v)))))

  (define (u16-le-ref b i) (bytevector-u16-ref b i (endianness little)))
  (define (u32-le-ref b i) (bytevector-u32-ref b i (endianness little)))
  (define (u64-le-ref b i) (bytevector-u64-ref b i (endianness little)))
  (define (s16-le-ref b i) (bytevector-s16-ref b i (endianness little)))
  (define (s32-le-ref b i) (bytevector-s32-ref b i (endianness little)))
  (define (s64-le-ref b i) (bytevector-s64-ref b i (endianness little)))
  (define (f32-le-ref b i) (bytevector-ieee-single-ref b i (endianness little)))
  (define (f64-le-ref b i) (bytevector-ieee-double-ref b i (endianness little)))
  (define (u16-be-ref b i) (bytevector-u16-ref b i (endianness big)))
  (define (u32-be-ref b i) (bytevector-u32-ref b i (endianness big)))
  (define (u64-be-ref b i) (bytevector-u64-ref b i (endianness big)))
  (define (s16-be-ref b i) (bytevector-s16-ref b i (endianness big)))
  (define (s32-be-ref b i) (bytevector-s32-ref b i (endianness big)))
  (define (s64-be-ref b i) (bytevector-s64-ref b i (endianness big)))
  (define (f32-be-ref b i) (bytevector-ieee-single-ref b i (endianness big)))
  (define (f64-be-ref b i) (bytevector-ieee-double-ref b i (endianness big)))
  (define (u16-le-set! b i v) (bytevector-u16-set! b i v (endianness little)))
  (define (u32-le-set! b i v) (bytevector-u32-set! b i v (endianness little)))
  (define (u64-le-set! b i v) (bytevector-u64-set! b i v (endianness little)))
  (define (s16-le-set! b i v) (bytevector-s16-set! b i v (endianness little)))
  (define (s32-le-set! b i v) (bytevector-s32-set! b i v (endianness little)))
  (define (s64-le-set! b i v) (bytevector-s64-set! b i v (endianness little)))
  (define (f32-le-set! b i v) (bytevector-ieee-single-set! b i v (endianness little)))
  (define (f64-le-set! b i v) (bytevector-ieee-double-set! b i v (endianness little)))
  (define (u16-be-set! b i v) (bytevector-u16-set! b i v (endianness big)))
  (define (u32-be-set! b i v) (bytevector-u32-set! b i v (endianness big)))
  (define (u64-be-set! b i v) (bytevector-u64-set! b i v (endianness big)))
  (define (s16-be-set! b i v) (bytevector-s16-set! b i v (endianness big)))
  (define (s32-be-set! b i v) (bytevector-s32-set! b i v (endianness big)))
  (define (s64-be-set! b i v) (bytevector-s64-set! b i v (endianness big)))
  (define (f32-be-set! b i v) (bytevector-ieee-single-set! b i v (endianness big)))
  (define (f64-be-set! b i v) (bytevector-ieee-double-set! b i v (endianness big)))

  (define int16-min (- (expt 2 15)))
  (define int16-max (- (expt 2 15) 1))
  (define int32-min (- (expt 2 31)))
  (define int32-max (- (expt 2 31) 1))

  (define-reader tody_bytes:read_u8 "read_u8" 1 bytevector-u8-ref)
  (define-reader tody_bytes:read_u16 "read_u16" 2 u16-le-ref)
  (define-reader tody_bytes:read_u32 "read_u32" 4 u32-le-ref)
  (define-reader tody_bytes:read_u64 "read_u64" 8 u64-le-ref)
  (define-reader tody_bytes:read_i16 "read_i16" 2 s16-le-ref)
  (define-reader tody_bytes:read_i32 "read_i32" 4 s32-le-ref)
  (define-reader tody_bytes:read_i64 "read_i64" 8 s64-le-ref)
  (define-reader tody_bytes:read_f32 "read_f32" 4 f32-le-ref)
  (define-reader tody_bytes:read_f64 "read_f64" 8 f64-le-ref)
  (define-reader tody_bytes:read_u16_be "read_u16_be" 2 u16-be-ref)
  (define-reader tody_bytes:read_u32_be "read_u32_be" 4 u32-be-ref)
  (define-reader tody_bytes:read_u64_be "read_u64_be" 8 u64-be-ref)
  (define-reader tody_bytes:read_i16_be "read_i16_be" 2 s16-be-ref)
  (define-reader tody_bytes:read_i32_be "read_i32_be" 4 s32-be-ref)
  (define-reader tody_bytes:read_i64_be "read_i64_be" 8 s64-be-ref)
  (define-reader tody_bytes:read_f32_be "read_f32_be" 4 f32-be-ref)
  (define-reader tody_bytes:read_f64_be "read_f64_be" 8 f64-be-ref)
  (define-writer tody_bytes:write_u8 "write_u8" 1 0 255 bytevector-u8-set!)
  (define-writer tody_bytes:write_u16 "write_u16" 2 0 #xFFFF u16-le-set!)
  (define-writer tody_bytes:write_u32 "write_u32" 4 0 #xFFFFFFFF u32-le-set!)
  (define-writer tody_bytes:write_u64 "write_u64" 8 0 #xFFFFFFFFFFFFFFFF u64-le-set!)
  (define-writer tody_bytes:write_i16 "write_i16" 2 int16-min int16-max s16-le-set!)
  (define-writer tody_bytes:write_i32 "write_i32" 4 int32-min int32-max s32-le-set!)
  (define-writer tody_bytes:write_i64 "write_i64" 8 int64-min int64-max s64-le-set!)
  (define-float-writer tody_bytes:write_f32 "write_f32" 4 f32-le-set!)
  (define-float-writer tody_bytes:write_f64 "write_f64" 8 f64-le-set!)
  (define-writer tody_bytes:write_u16_be "write_u16_be" 2 0 #xFFFF u16-be-set!)
  (define-writer tody_bytes:write_u32_be "write_u32_be" 4 0 #xFFFFFFFF u32-be-set!)
  (define-writer tody_bytes:write_u64_be "write_u64_be" 8 0 #xFFFFFFFFFFFFFFFF u64-be-set!)
  (define-writer tody_bytes:write_i16_be "write_i16_be" 2 int16-min int16-max s16-be-set!)
  (define-writer tody_bytes:write_i32_be "write_i32_be" 4 int32-min int32-max s32-be-set!)
  (define-writer tody_bytes:write_i64_be "write_i64_be" 8 int64-min int64-max s64-be-set!)
  (define-float-writer tody_bytes:write_f32_be "write_f32_be" 4 f32-be-set!)
  (define-float-writer tody_bytes:write_f64_be "write_f64_be" 8 f64-be-set!)

  (define (tody_bytes:read_ptr b i)
    (check-index "read_ptr" b i 8)
    (bytevector-u64-native-ref b i))
  (define (tody_bytes:write_ptr b i p)
    (check-index "write_ptr" b i 8)
    (bytevector-u64-native-set! b i p))

  (define (tody_bytes:from_ptr p n)
    (when (eqv? p 0) (panic "bytes.from_ptr: NULL pointer"))
    (unless (and (fixnum? n) (fx>= n 0))
      (panic (string-append "bytes.from_ptr: negative length " (number->string n))))
    (copy-in p n))

  (define (tody_bytes:to_ptr p b)
    (when (eqv? p 0) (panic "bytes.to_ptr: NULL pointer"))
    (libc!)
    (when (> (bytevector-length b) 0)
      (c-memcpy-out p b (bytevector-length b))))

  (define (tody_bytes:ptr_string p) (tody_ffi:from-cstr p))

  (define c-errno-location #f)

  (define (errno)
    (unless c-errno-location
      (set! c-errno-location
        (if macos?
            (tody_ffi:resolve "c" "__error" (lambda () (foreign-procedure "__error" () void*)))
            (tody_ffi:resolve "c" "__errno_location" (lambda () (foreign-procedure "__errno_location" () void*))))))
    (foreign-ref 'int (c-errno-location) 0))

  (define (tody_ffi:with-errno f)
    (with-interrupts-disabled
      (let ((n (f)))
        (vector n (if (< n 0) (errno) 0)))))

  (define c-realpath #f)

  (define (tody_sys:realpath path)
    (unless c-realpath
      (load-lib! "c")
      (set! c-realpath
        (if (foreign-entry? "realpath")
            (foreign-procedure "realpath" (string u8*) uptr)
            (lambda (path buf) 0))))
    (let ((buf (make-bytevector 4096 0)))
      (if (eqv? (c-realpath path buf) 0)
          path
          (let loop ((n 0))
            (if (fx= (bytevector-u8-ref buf n) 0)
                (utf8->string (bytevector-truncate! buf n))
                (loop (fx+ n 1))))))))
