```
(* ===================== ЛЕКСИКА ===================== *)
(* --- пробелы/комментарии --- *)
WS            ::= [ \t]+                     (* пропускается *)
NEWLINE       ::= "\r\n" | "\n"              (* может вставить SEMI *)
LineComment   ::= "//" [^\n]*                (* пропускается *)
BlockComment  ::= "/*" .*? "*/"              (* пропускается *)

(* --- идентификаторы/литералы --- *)

Ident         ::= [A-Za-z_][A-Za-z0-9_]*
Int           ::= [0-9]+
NilLit        ::= "nil"
BoolLit       ::= "true" | "false"

(* --- пунктуация --- *)

Semi          ::= ";"            (* SEMI *)
Comma         ::= ","            (* COMMA *)
LParen        ::= "("            (* LPAREN *)
RParen        ::= ")"            (* RPAREN *)
LBrace        ::= "{"            (* LBRACE *)
RBrace        ::= "}"            (* RBRACE *)
LBrack        ::= "["            (* LBRACK *)
RBrack        ::= "]"            (* RBRACK *)
Dot           ::= "."            (* DOT *)

(* --- операторы --- *)

Assign        ::= "="
Op2           ::= "==" | "!=" | "<=" | ">=" | "&&" | "||"
Op1           ::= "+" | "-" | "*" | "/" | "%" | "&" | "|" | "~"
               |  "!" | "<" | ">" | "@"

(* --- ключевые слова --- *)

Kw            ::= "package" | "const" | "type" | "var"
               |  "func" | "function"       
               (* "function" лексически -> токен FUNC *)
               |  "struct" | "class" | "dynvar"
               |  "if" | "else" | "while" | "for" | "return"
               |  "int" | "char" | "nil" | "true" | "false" | "weak"

(* --- спец. лексические правила --- *)

WeakRefReadLex  ::= "weak-ref-read"   
(* Ident со значением "weak_ref_read" *)
WeakRefWriteLex ::= "weak-ref-write"  
(* Ident со значением "weak_ref_write" *)

(* --- Автоматическая вставка ';' --- *)

(* При встрече NEWLINE лексер вставляет SEMI, если предыдущий 
значимый токен: Ident, Int, TRUE, FALSE, NIL, RPAREN, RBRACK, 
RBRACE,RETURN, INT_T, CHAR_T.
В конце файла лексер также добавляет SEMI по тому же правилу,
затем добавляет EOF. *)

EOF           ::= "<eof>"

(* ================= ВЕРХНИЙ УРОВЕНЬ ================= *)
(* package-декларация опциональна: если её нет, package="main". *)
Program       ::= PackageDecl? Semi* TopDecl* EOF
PackageDecl   ::= "package" Ident Semi
TopDecl       ::= ConstDecl
               |  TypeDecl
               |  GlobalVarDecl
               |  FuncDecl

(* Между top-level декларациями допускаются лишние ';' 
(включая вставленные). *)

ConstDecl     ::= "const" Ident Assign ConstExpr Semi
TypeDecl      ::= "type" Ident (Assign)? Type Semi
GlobalVarDecl ::= "var" Ident SimpleType (Assign ConstInit)? Semi
FuncDecl      ::= "func" Ident "(" ParamList? ")" SimpleType? Body

(* ============ КОНСТАНТЫ И ИНИЦИАЛИЗАЦИЯ ============ *)
ConstExpr     ::= "(" ConstExpr ")"
               |  Int
               |  Ident
(* Важно: nil НЕ является ConstExpr. *)

ExprInit      ::= "&" Ident
               |  ConstExpr
ConstInit     ::= "{" (ExprInit (Comma ExprInit)*)? "}"
               |  ExprInit
(* Важно: хвостовая запятая в { ... } не поддержана: 
{1,2,} -> ошибка. *)

(* ===================== ТИПЫ ===================== *)
Type          ::= Struct
               |  Class
               |  DynVar
               |  SimpleType

(* Реализованный синтаксис префиксов типов: *, @, @weak, 
[] и [Len]. *)
SimpleType    ::= TypePrefix* TypeAtom
TypePrefix    ::= "*"
               |  "@"                      (* ManagedPtrType *)
               |  "@" "weak"               (* WeakRefType *)
               |  "[" "]"                  (* SliceType, т.е. []T *)
               |  "[" ArrayLen "]"         (* ArrayType, т.е. [N]T *)
ArrayLen      ::= Int | Ident
TypeAtom      ::= BuiltinType
               |  Ident
               |  FuncType
BuiltinType   ::= "int" | "char"

(* Тип функции: func(<типы параметров>) <тип_результата>
   Важно: имена параметров в func-type синтаксически допускаются,
   но НЕ сохраняются в AST 
   (FuncType.params хранит только TypeNode). *)
FuncType      ::= "func" "(" FuncParamTypeList? ")" SimpleType
FuncParamTypeList ::= FuncParamType (Comma FuncParamType)*
FuncParamType ::= SimpleType
               |  Ident SimpleType
(* Примечание: форма "Ident SimpleType" распознаётся 
эвристикой парсера как "имя+тип", но имя просто проглатывается. *)

(* -------- struct / class / dynvar -------- *)
Struct        ::= "struct" "{" FieldDecls? Semi* "}"
(* Доп. правило парсера: если после полей в struct 
    встречается "func" -> ошибка
   ("Methods are only allowed inside 'class'"). 
*)
Class         ::= "class" ClassBases? "{" 
                    FieldDecls? Semi* MethodDecl* Semi* "}"
ClassBases    ::= "(" BaseClassList? ")"
BaseClassList ::= Ident (Comma Ident)*
DynVar        ::= "dynvar" "{" FieldDecls? Semi* "}"

(* Поля читаются одинаково для struct/class/dynvar:
   - пока следующий токен Ident -> поле;
   - после "name type" требуется ';', 
        кроме случая когда дальше сразу '}'.
*)

FieldDecls    ::= FieldDecl (Semi FieldDecl)* Semi?
FieldDecl     ::= Ident SimpleType
MethodDecl    ::= "func" MethodHead SimpleType? Body
MethodHead    ::= Ident "(" ParamList? ")"
               |  "(" Ident SimpleType ")" Ident "(" ParamList? ")"

(* ============ ПАРАМЕТРЫ ФУНКЦИЙ/МЕТОДОВ ============ *)
ParamList     ::= Param (Comma Param)*
Param         ::= Ident SimpleType

(* =========== ТЕЛА ФУНКЦИЙ, ЛОКАЛЬНЫЕ VAR =========== *)
(* Тело функции: сначала локальные var (0+), затем операторы.
   Внутри вложенных блоков 'var' запрещены (парсерная ошибка). *)
Body          ::= "{" LocalVarDecl* StmtSeq "}"
LocalVarDecl  ::= "var" Ident SimpleType (Assign ConstInit)? Semi

(* ================ БЛОКИ И ОПЕРАТОРЫ ================ *)
Block         ::= "{" StmtSeq "}"
StmtSeq       ::= (Semi* Stmt Semi?)*
Stmt          ::= IfStmt
               |  WhileStmt
               |  ForStmt
               |  ReturnStmt
               |  Block
               |  SimpleStmt
IfStmt        ::= "if" BExpr Block ("else" Block)?
WhileStmt     ::= "while" BExpr Block
ForStmt       ::= "for" BExpr Block

ReturnStmt    ::= "return" AExpr ReturnTerminator
ReturnTerminator ::= Semi | ε
(* ε разрешено только если следующий токен — '}' (RBRACE).
   Иначе требуется ';'. *)

(* ======== SIMPLE STMT: ВЫЗОВ И ПРИСВАИВАНИЕ ======== *)
SimpleStmt    ::= CallStmt | AssignStmt
CallStmt      ::= Ident "(" ArgList? ")"
AssignStmt    ::= LhsList Assign ExprList
LhsList       ::= Lhs (Comma Lhs)*
ExprList      ::= AExpr (Comma AExpr)*

(* ============== LHS (адресуемые места) ============== *)
Lhs           ::= "*" APrimary
               |  Ident
               |  APrimary "." Ident
               |  APrimary "[" AExpr "]"
(* Фактически parse_lhs() парсит либо "* APrimary", либо APrimary
   и затем проверяет что результат — Ident/Field/Index. *)

(* ================= БУЛЕВЫ ВЫРАЖЕНИЯ ================= *)
BExpr         ::= BAnd ("||" BAnd)*
BAnd          ::= BNot ("&&" BNot)*
BNot          ::= "!" BNot | BAtom
BAtom         ::= "(" BExpr ")"
               |  BoolLit
               |  Rel
Rel           ::= AExpr ("==" | "!=" | "<" | ">" | "<=" | ">=") AExpr
(* Важно: просто "if x { ... }" НЕ допускается.
   В BAtom после AExpr обязан идти RelOp, иначе ошибка. *)

(* ===================== АРИФМЕТИЧЕСКИЕ ВЫРАЖЕНИЯ ===================== *)

AExpr         ::= Mul (("+" | "-" | "|" | "~") Mul)*
Mul           ::= Unary (("*" | "/" | "%" | "&") Unary)*

Unary         ::= "-" Unary
               |  "*" Unary
               |  "&" Unary
               |  APrimary


(* ========= ПЕРВИЧНЫЕ ВЫРАЖЕНИЯ И ПОСТФИКСЫ ========= *)
(* Явные касты: int(expr), char(expr) — 
    отличаются от обычного вызова. *)
CastExpr      ::= ("int" | "char") "(" AExpr ")"
PrimaryAtom   ::= CastExpr
               |  CallA
               |  Ident
               |  Int
               |  NilLit
               |  "(" AExpr ")"
Postfix       ::= "." Ident
               |  "[" AExpr "]"
               |  ".(" TypeName ")"      (* нисходящее приведение *)
TypeName      ::= Ident | "int" | "char"
APrimary      ::= PrimaryAtom Postfix*

(* ====================== ВЫЗОВЫ ====================== *)
CallA         ::= Ident "(" ArgList? ")"
ArgList       ::= Arg (Comma Arg)*
Arg           ::= AExpr
```