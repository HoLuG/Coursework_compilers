from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple, Dict, Set
import re


# ============================== TOKENS ==============================

@dataclass
class Token:
    typ: str
    val: str
    line: int
    col: int
    inserted: bool = False


# =============================== LEXER ==============================

class Lexer:
    KEYWORDS = {
        "package", "const", "type", "var",
        "func", "function", "struct",
        "class", "dynvar",
        "if", "else", "while", "for", "return",
        "true", "false",
        "int", "char", "nil", "weak",
    }

    TOKEN_SPEC = [
        ("WS", r"[ \t]+"),
        ("NEWLINE", r"\r\n|\n"),
        ("LINE_COMMENT", r"//[^\n]*"),  # сначала комментарии
        ("BLOCK_COMMENT", r"/\*.*?\*/"),  # потом OP1 с '/'

        # специальные встроенные функции НУИЯП-стиля
        ("WEAK_REF_READ", r"weak-ref-read"),
        ("WEAK_REF_WRITE", r"weak-ref-write"),

        ("OP2", r"(:=|==|!=|<=|>=|&&|\|\|)"),
        ("PUNC", r"[()\[\]{};,\.]"),
        ("OP1", r"[+\-*/%&|~!=<>@]"),
        ("INT", r"\d+"),
        ("IDENT", r"[A-Za-z_][A-Za-z0-9_]*"),
    ]

    MASTER_RE = re.compile(
        "|".join(f"(?P<{n}>{p})" for n, p in TOKEN_SPEC),
        re.DOTALL
    )

    PUNC_MAP = {
        "(": "LPAREN", ")": "RPAREN",
        "[": "LBRACK", "]": "RBRACK",
        "{": "LBRACE", "}": "RBRACE",
        ";": "SEMI", ",": "COMMA", ".": "DOT",
    }

    OP_MAP = {
        "==": "EQEQ", "!=": "NEQ", "<=": "LE", ">=": "GE",
        "&&": "ANDAND", "||": "OROR",
        "+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH", "%": "PERCENT",
        "&": "AMP", "|": "BAR", "~": "TILDE",
        "!": "BANG", "<": "LT", ">": "GT", "=": "ASSIGN",
        "@": "AT",
    }

    SEMI_OK = {
        "IDENT", "INT", "TRUE", "FALSE", "NIL",
        "RPAREN", "RBRACK", "RBRACE",
        "RETURN", "INT_T", "CHAR_T",
    }

    def __init__(self, source: str):
        self.s = source

    def tokenize(self) -> List[Token]:
        out: List[Token] = []
        pos = 0
        line, col = 1, 1
        last_sig: Optional[Token] = None

        while pos < len(self.s):
            m = self.MASTER_RE.match(self.s, pos)
            if not m:
                raise SyntaxError(f"Unexpected char {self.s[pos]!r} at {line}:{col}")

            kind = m.lastgroup
            text = m.group(kind)
            start_line, start_col = line, col

            if kind == "WS":
                pass

            elif kind == "NEWLINE":
                if last_sig and last_sig.typ in self.SEMI_OK:
                    out.append(Token("SEMI", ";", start_line, start_col, inserted=True))
                last_sig = None
                line += 1
                col = 0

            elif kind == "LINE_COMMENT":
                pass

            elif kind == "BLOCK_COMMENT":
                for ch in text:
                    if ch == "\n":
                        line += 1
                        col = 1
                    else:
                        col += 1
                pos = m.end()
                continue

            elif kind in {"WEAK_REF_READ", "WEAK_REF_WRITE"}:
                canonical = "weak_ref_read" if kind == "WEAK_REF_READ" else "weak_ref_write"
                tok = Token("IDENT", canonical, start_line, start_col)
                out.append(tok)
                last_sig = tok

            elif kind == "PUNC":
                ttype = self.PUNC_MAP[text]
                tok = Token(ttype, text, start_line, start_col)
                out.append(tok)
                last_sig = None if ttype == "SEMI" else tok

            elif kind in {"OP2", "OP1"}:
                ttype = self.OP_MAP[text]
                tok = Token(ttype, text, start_line, start_col)
                out.append(tok)
                last_sig = tok

            elif kind == "INT":
                tok = Token("INT", text, start_line, start_col)
                out.append(tok)
                last_sig = tok

            elif kind == "IDENT":
                lw = text
                if lw in self.KEYWORDS:
                    if lw == "true":
                        tok = Token("TRUE", lw, start_line, start_col)
                    elif lw == "false":
                        tok = Token("FALSE", lw, start_line, start_col)
                    elif lw == "int":
                        tok = Token("INT_T", lw, start_line, start_col)
                    elif lw == "char":
                        tok = Token("CHAR_T", lw, start_line, start_col)
                    elif lw == "nil":
                        tok = Token("NIL", lw, start_line, start_col)
                    elif lw == "weak":
                        tok = Token("WEAK", lw, start_line, start_col)
                    elif lw == "function":
                        tok = Token("FUNC", lw, start_line, start_col)
                    else:
                        tok = Token(lw.upper(), lw, start_line, start_col)
                else:
                    tok = Token("IDENT", lw, start_line, start_col)
                out.append(tok)
                last_sig = tok

            else:
                raise AssertionError("unknown token kind")

            pos = m.end()
            col += len(text)

        if out and out[-1].typ != "SEMI":
            if last_sig and last_sig.typ in self.SEMI_OK:
                out.append(Token("SEMI", ";", line, col, inserted=True))
        out.append(Token("EOF", "<eof>", line, col))
        return out


def dump_tokens(tokens: List[Token]) -> str:
    out = []
    for t in tokens:
        if t.typ == "SEMI":
            src = "inserted" if t.inserted else "explicit"
            out.append(f"{t.line:>3}:{t.col:<3} SEMI ({src})")
        else:
            out.append(f"{t.line:>3}:{t.col:<3} {t.typ:<10} {t.val}")
    return "\n".join(out)


# ================================ AST ===============================

@dataclass
class Program:
    package: str
    decls: List["TopDecl"] = field(default_factory=list)


@dataclass
class TopDecl: ...


@dataclass
class ConstDecl(TopDecl):
    name: str
    expr: "ConstExpr"


@dataclass
class TypeDecl(TopDecl):
    name: str
    typ: "TypeNode"


@dataclass
class VarDecl(TopDecl):
    name: str
    typ: "TypeNode"
    init: Optional["ConstInit"] = None


@dataclass
class FuncDecl(TopDecl):
    name: str
    params: List[Tuple[str, "TypeNode"]]
    ret_type: Optional["TypeNode"]
    body: "Body"


# -------- Types --------

@dataclass
class TypeNode: ...


@dataclass
class TypeName(TypeNode):
    name: str


@dataclass
class PtrType(TypeNode):
    base: TypeNode


@dataclass
class ArrayType(TypeNode):
    length: "ConstLen"
    base: TypeNode


@dataclass
class SliceType(TypeNode):
    base: TypeNode


@dataclass
class FuncType(TypeNode):
    params: List[TypeNode]
    ret: TypeNode


@dataclass
class ConstLen:
    name: Optional[str] = None
    value: Optional[int] = None


@dataclass
class StructType(TypeNode):
    fields: List[Tuple[str, TypeNode]]


@dataclass
class MethodDecl:
    name: str
    params: List[Tuple[str, TypeNode]]
    ret_type: Optional[TypeNode]
    body: "Body"


@dataclass
class ClassType(TypeNode):
    fields: List[Tuple[str, TypeNode]]
    methods: List[MethodDecl]
    bases: List[str] = field(default_factory=list)


@dataclass
class DynVarType(TypeNode):
    fields: List[Tuple[str, TypeNode]]


@dataclass
class ManagedPtrType(TypeNode):
    base: TypeNode


@dataclass
class NilType(TypeNode):
    """Специальный тип для литерала nil."""
    pass


# -------- Body / Stmt --------

@dataclass
class Body:
    locals: List["LocalVarDecl"]
    stmts: List["Stmt"]


@dataclass
class Stmt: ...


@dataclass
class Block(Stmt):
    stmts: List[Stmt]


@dataclass
class LocalVarDecl:
    name: str
    typ: TypeNode
    init: Optional["ConstInit"] = None


@dataclass
class Assign(Stmt):
    lhs: "Lhs"
    rhs: "AExpr"


@dataclass
class MultiAssign(Stmt):
    """Множественное присваивание: x, y = 1, 2"""
    lhs_list: List["Lhs"]
    rhs_list: List["AExpr"]


@dataclass
class ExprStmt(Stmt):
    call: "Call"


@dataclass
class IfStmt(Stmt):
    cond: "BExpr"
    then: Block
    els: Optional[Block]


@dataclass
class WhileStmt(Stmt):
    cond: "BExpr"
    body: Block


@dataclass
class ReturnStmt(Stmt):
    expr: "AExpr"


# -------- LHS --------

@dataclass
class Lhs: ...


@dataclass
class LhsIdent(Lhs):
    name: str


@dataclass
class LhsDeref(Lhs):
    base: "APrimary"


@dataclass
class LhsField(Lhs):
    base: "APrimary"
    field: str


@dataclass
class LhsIndex(Lhs):
    base: "APrimary"
    index: "AExpr"


# -------- Expressions --------

@dataclass
class Expr: ...


@dataclass
class Call(Expr):
    name: str
    args: List["Arg"]


@dataclass
class Arg:
    expr: "AExpr"


# AExpr

@dataclass
class AExpr(Expr): ...


@dataclass
class ABinary(AExpr):
    op: str
    left: AExpr
    right: AExpr


@dataclass
class AUnary(AExpr):
    op: str
    expr: AExpr


@dataclass
class APrimary(AExpr): ...


@dataclass
class AIdent(APrimary):
    name: str


@dataclass
class AInt(APrimary):
    value: int


@dataclass
class ANil(APrimary):
    """Литерал nil."""
    pass


@dataclass
class AGroup(APrimary):
    inner: AExpr


@dataclass
class ACall(APrimary):
    call: Call


@dataclass
class AField(APrimary):
    base: APrimary
    field: str


@dataclass
class AIndex(APrimary):
    base: APrimary
    index: AExpr


@dataclass
class ADowncast(APrimary):
    base: APrimary
    target: TypeNode  # TypeName(ClassName)


# BExpr

@dataclass
class BExpr(Expr): ...


@dataclass
class BUnary(BExpr):
    op: str
    expr: BExpr


@dataclass
class BBinary(BExpr):
    op: str
    left: BExpr
    right: BExpr


@dataclass
class BRel(BExpr):
    op: str
    left: AExpr
    right: AExpr


@dataclass
class BBool(BExpr):
    value: bool


@dataclass
class BGroup(BExpr):
    inner: BExpr


# Const expr/init

@dataclass
class ConstExpr: ...


@dataclass
class CInt(ConstExpr):
    value: int


@dataclass
class CName(ConstExpr):
    name: str


@dataclass
class CAddr(ConstExpr):
    name: str  # &name


@dataclass
class ConstInit:
    values: List[ConstExpr]


@dataclass
class ACast(APrimary):
    target: TypeNode
    expr: AExpr


@dataclass
class WeakRefType(TypeNode):
    base: TypeNode  # @weak T – слабая ссылка на dynvar-тип T


# ============================== PARSER ==============================

class ParseError(RuntimeError):
    def __init__(self, msg: str, tok: Token):
        super().__init__(f"{msg} at {tok.line}:{tok.col} near '{tok.val}'")
        self.tok = tok


class Parser:
    BOOL_TOKENS = {
        "EQEQ", "NEQ", "LT", "GT", "LE", "GE",
        "ANDAND", "OROR", "BANG", "TRUE", "FALSE"
    }

    def __init__(self, tokens: Sequence[Token]):
        self.toks = list(tokens)
        self.pos = 0

    # --- helpers ---

    def peek(self, n: int = 0) -> Token:
        i = self.pos + n
        if i >= len(self.toks):
            return self.toks[-1]
        return self.toks[i]

    def accept(self, typ: str) -> Optional[Token]:
        if self.peek().typ == typ and typ != "EOF":
            t = self.peek()
            self.pos += 1
            return t
        return None

    def expect(self, typ: str) -> Token:
        t = self.peek()
        if t.typ != typ:
            raise ParseError(f"Expected {typ}", t)
        self.pos += 1
        return t

    def _lookahead_has_bool(self, end_tokens: set[str]) -> bool:
        j, depth = 0, 0
        while True:
            t = self.peek(j)
            if t.typ == "EOF":
                return False
            if t.typ in end_tokens and depth == 0:
                return False
            if t.typ == "LPAREN":
                depth += 1
            elif t.typ == "RPAREN":
                depth -= 1
            if t.typ in self.BOOL_TOKENS:
                return True
            j += 1

    # =================== Program / TopDecl ===================

    def parse_program(self) -> Program:
        pkg = "main"
        if self.peek().typ == "PACKAGE":
            self.expect("PACKAGE")
            pkg = self.expect("IDENT").val
            self.expect("SEMI")
            while self.accept("SEMI"):
                pass

        decls: List[TopDecl] = []
        while self.peek().typ != "EOF":
            decls.append(self.parse_top_decl())
            while self.accept("SEMI"):
                pass

        return Program(pkg, decls)

    def parse_top_decl(self) -> TopDecl:
        t = self.peek()
        if t.typ == "CONST":
            return self.parse_const_decl()
        if t.typ == "TYPE":
            return self.parse_type_decl()
        if t.typ == "VAR":
            return self.parse_global_var_decl()
        if t.typ == "FUNC":
            return self.parse_func_decl()
        raise ParseError("Expected top-level declaration", t)

    # ---------------- ConstDecl / ConstExpr -----------------

    def parse_const_decl(self) -> ConstDecl:
        self.expect("CONST")
        name = self.expect("IDENT").val
        self.expect("ASSIGN")
        cexpr = self.parse_const_expr()
        self.expect("SEMI")
        return ConstDecl(name, cexpr)

    def parse_const_expr(self) -> ConstExpr:
        if self.accept("LPAREN"):
            inner = self.parse_const_expr()
            self.expect("RPAREN")
            return inner
        if self.peek().typ == "INT":
            return CInt(int(self.expect("INT").val))
        if self.peek().typ == "IDENT":
            return CName(self.expect("IDENT").val)
        raise ParseError("Expected const expression", self.peek())

    def parse_expr_init(self) -> ConstExpr:
        if self.accept("AMP"):
            name = self.expect("IDENT").val
            return CAddr(name)
        return self.parse_const_expr()

    def parse_const_init(self) -> ConstInit:
        if self.accept("LBRACE"):
            vals: List[ConstExpr] = []
            if self.peek().typ != "RBRACE":
                vals.append(self.parse_expr_init())
                while self.accept("COMMA"):
                    vals.append(self.parse_expr_init())
            self.expect("RBRACE")
            return ConstInit(vals)
        return ConstInit([self.parse_expr_init()])

    # ========================= TYPES =========================

    def parse_type_decl(self) -> TypeDecl:
        self.expect("TYPE")
        name = self.expect("IDENT").val
        self.accept("ASSIGN")
        typ = self.parse_type()
        self.expect("SEMI")
        return TypeDecl(name, typ)

    def parse_type(self) -> TypeNode:
        t = self.peek()
        if t.typ == "STRUCT":
            return self.parse_struct_type()
        if t.typ == "CLASS":
            return self.parse_class_type()
        if t.typ == "DYNVAR":
            return self.parse_dynvar_type()
        return self.parse_simple_type()

    def parse_simple_type(self) -> TypeNode:
        prefixes: List[Tuple[str, Optional[ConstLen]]] = []
        while True:
            if self.accept("STAR"):
                prefixes.append(("ptr", None))
                continue
            if self.peek().typ == "AT":
                self.expect("AT")
                if self.peek().typ == "WEAK":
                    self.expect("WEAK")
                    prefixes.append(("weak", None))
                else:
                    prefixes.append(("managed", None))
                continue
            if self.accept("LBRACK"):
                if self.accept("RBRACK"):
                    prefixes.append(("slice", None))
                    continue
                clen = self.parse_array_len()
                self.expect("RBRACK")
                prefixes.append(("array", clen))
                continue
            break

        if self.peek().typ == "FUNC":
            base: TypeNode = self.parse_func_type()
        else:
            if self.peek().typ in {"INT_T", "CHAR_T"}:
                base = TypeName(self.peek().val)
                self.pos += 1
            else:
                base = TypeName(self.expect("IDENT").val)

        for tag, clen in reversed(prefixes):
            if tag == "ptr":
                base = PtrType(base)
            elif tag == "managed":
                base = ManagedPtrType(base)
            elif tag == "weak":
                base = WeakRefType(base)
            elif tag == "array":
                base = ArrayType(clen, base)
            elif tag == "slice":
                base = SliceType(base)
        return base

    def parse_func_type(self) -> FuncType:
        self.expect("FUNC")
        self.expect("LPAREN")
        params: List[TypeNode] = []
        if self.peek().typ != "RPAREN":
            params.append(self.parse_func_param_type())
            while self.accept("COMMA"):
                params.append(self.parse_func_param_type())
        self.expect("RPAREN")
        ret = self.parse_simple_type()
        return FuncType(params, ret)

    def parse_func_param_type(self) -> TypeNode:
        if self.peek().typ == "IDENT":
            t1 = self.peek(1).typ
            if t1 in {"STAR", "LBRACK", "AT", "INT_T", "CHAR_T", "IDENT", "FUNC"}:
                save_pos = self.pos
                self.expect("IDENT")
                if self.peek().typ not in {"STAR", "LBRACK", "AT", "INT_T", "CHAR_T", "IDENT", "FUNC"}:
                    self.pos = save_pos
                else:
                    return self.parse_simple_type()
        return self.parse_simple_type()

    def parse_array_len(self) -> ConstLen:
        if self.peek().typ == "INT":
            return ConstLen(value=int(self.expect("INT").val))
        if self.peek().typ == "IDENT":
            return ConstLen(name=self.expect("IDENT").val)
        raise ParseError("Expected array length (INT or IDENT)", self.peek())

    def parse_struct_type(self) -> StructType:
        self.expect("STRUCT")
        self.expect("LBRACE")
        fields: List[Tuple[str, TypeNode]] = []
        while self.peek().typ == "IDENT":
            fname = self.expect("IDENT").val
            ftype = self.parse_simple_type()
            if self.peek().typ != "RBRACE":
                self.expect("SEMI")
            fields.append((fname, ftype))

        while self.accept("SEMI"):
            pass

        if self.peek().typ == "FUNC":
            raise ParseError(
                "Methods are only allowed inside 'class', not 'struct'",
                self.peek()
            )

        self.expect("RBRACE")
        return StructType(fields)

    def parse_class_type(self) -> ClassType:
        self.expect("CLASS")
        bases: List[str] = []
        if self.accept("LPAREN"):
            if self.peek().typ != "RPAREN":
                bases.append(self.expect("IDENT").val)
                while self.accept("COMMA"):
                    bases.append(self.expect("IDENT").val)
            self.expect("RPAREN")
        self.expect("LBRACE")
        fields: List[Tuple[str, TypeNode]] = []
        methods: List[MethodDecl] = []
        while self.peek().typ == "IDENT":
            fname = self.expect("IDENT").val
            ftype = self.parse_simple_type()
            if self.peek().typ != "RBRACE":
                self.expect("SEMI")
            fields.append((fname, ftype))

        while self.accept("SEMI"):
            pass

        while self.peek().typ == "FUNC":
            methods.append(self.parse_method_decl())
            while self.accept("SEMI"):
                pass

        while self.accept("SEMI"):
            pass

        self.expect("RBRACE")
        return ClassType(fields, methods, bases)

    def parse_method_decl(self) -> MethodDecl:
        self.expect("FUNC")
        params: List[Tuple[str, TypeNode]] = []

        if self.accept("LPAREN"):
            recv_name = self.expect("IDENT").val
            recv_type = self.parse_simple_type()
            self.expect("RPAREN")

            name = self.expect("IDENT").val

            self.expect("LPAREN")
            params.append((recv_name, recv_type))
            if self.peek().typ != "RPAREN":
                params.append(self.parse_param())
                while self.accept("COMMA"):
                    params.append(self.parse_param())
            self.expect("RPAREN")
        else:
            name = self.expect("IDENT").val
            self.expect("LPAREN")
            if self.peek().typ != "RPAREN":
                params.append(self.parse_param())
                while self.accept("COMMA"):
                    params.append(self.parse_param())
            self.expect("RPAREN")

        ret_type: Optional[TypeNode] = None
        if self.peek().typ in {"STAR", "LBRACK", "AT", "INT_T", "CHAR_T", "IDENT", "FUNC"}:
            ret_type = self.parse_simple_type()

        body = self.parse_body()
        return MethodDecl(name, params, ret_type, body)

    def parse_dynvar_type(self) -> DynVarType:
        self.expect("DYNVAR")
        self.expect("LBRACE")
        fields: List[Tuple[str, TypeNode]] = []
        while self.peek().typ == "IDENT":
            fname = self.expect("IDENT").val
            ftype = self.parse_simple_type()
            if self.peek().typ != "RBRACE":
                self.expect("SEMI")
            fields.append((fname, ftype))
        while self.accept("SEMI"):
            pass
        self.expect("RBRACE")
        return DynVarType(fields)

    # ==================== VAR/FUNC DECLС ====================

    def parse_global_var_decl(self) -> VarDecl:
        self.expect("VAR")
        name = self.expect("IDENT").val
        typ = self.parse_simple_type()
        init: Optional[ConstInit] = None
        if self.accept("ASSIGN"):
            init = self.parse_const_init()
        self.expect("SEMI")
        return VarDecl(name, typ, init)

    def parse_func_decl(self) -> FuncDecl:
        self.expect("FUNC")
        name = self.expect("IDENT").val
        self.expect("LPAREN")
        params: List[Tuple[str, TypeNode]] = []
        if self.peek().typ != "RPAREN":
            params.append(self.parse_param())
            while self.accept("COMMA"):
                params.append(self.parse_param())
        self.expect("RPAREN")
        ret_type: Optional[TypeNode] = None
        if self.peek().typ in {"STAR", "LBRACK", "AT", "INT_T", "CHAR_T", "IDENT", "FUNC"}:
            ret_type = self.parse_simple_type()
        body = self.parse_body()
        return FuncDecl(name, params, ret_type, body)

    def parse_param(self) -> Tuple[str, TypeNode]:
        name = self.expect("IDENT").val
        typ = self.parse_simple_type()
        return name, typ

    def parse_body(self) -> Body:
        self.expect("LBRACE")
        locals_: List[LocalVarDecl] = []
        while self.peek().typ == "VAR":
            locals_.append(self.parse_local_var_decl())
        stmts: List[Stmt] = []
        while self.peek().typ not in {"RBRACE", "EOF"}:
            while self.accept("SEMI"):
                pass
            if self.peek().typ in {"RBRACE", "EOF"}:
                break
            st = self.parse_stmt()
            stmts.append(st)
            if self.peek().typ == "SEMI":
                self.expect("SEMI")
        self.expect("RBRACE")
        return Body(locals_, stmts)

    def parse_local_var_decl(self) -> LocalVarDecl:
        self.expect("VAR")
        name = self.expect("IDENT").val
        typ = self.parse_simple_type()
        init: Optional[ConstInit] = None
        if self.accept("ASSIGN"):
            init = self.parse_const_init()
        self.expect("SEMI")
        return LocalVarDecl(name, typ, init)

    # ===================== Statements / Blocks =====================

    def parse_block(self) -> Block:
        self.expect("LBRACE")
        stmts: List[Stmt] = []
        while True:
            while self.accept("SEMI"):
                pass
            t = self.peek()
            if t.typ in {"RBRACE", "EOF"}:
                break
            if t.typ == "VAR":
                raise ParseError(
                    "Local var declarations are only allowed at the beginning of a function body",
                    t
                )
            st = self.parse_stmt()
            stmts.append(st)
            if self.peek().typ == "SEMI":
                self.expect("SEMI")
        self.expect("RBRACE")
        return Block(stmts)

    def parse_stmt(self) -> Stmt:
        t = self.peek()
        if t.typ == "IF":
            return self.parse_if_stmt()
        if t.typ == "WHILE":
            return self.parse_while_stmt()
        if t.typ == "FOR":
            return self.parse_for_stmt()
        if t.typ == "RETURN":
            return self.parse_return_stmt_optsemi()
        if t.typ == "LBRACE":
            return self.parse_block()
        return self.parse_simple_stmt()

    # -------- SimpleStmt с поддержкой множественного присваивания --------

    # SimpleStmt ::= AssignStmt | ExprStmt
    # AssignStmt ::= LhsList "=" ExprList
    # LhsList    ::= Lhs ("," Lhs)*
    # ExprList   ::= AExpr ("," AExpr)*
    def parse_simple_stmt(self) -> Stmt:
        # Вызов как оператор: foo(...)
        if self.peek().typ == "IDENT" and self.peek(1).typ == "LPAREN":
            call = self.parse_call()
            return ExprStmt(call)

        # Lhs-список
        lhs_list: List[Lhs] = [self.parse_lhs()]
        while self.accept("COMMA"):
            lhs_list.append(self.parse_lhs())

        self.expect("ASSIGN")

        # Rhs-список
        rhs_list: List[AExpr] = []

        def parse_rhs_one() -> AExpr:
            # запрещаем логические/реляционные операторы внутри AExpr,
            # до ',', ';' или '}'.
            if self._lookahead_has_bool({"SEMI", "RBRACE", "COMMA"}):
                raise ParseError(
                    "Boolean operators are not allowed in arithmetic RHS of '='",
                    self.peek()
                )
            return self.parse_aexpr()

        rhs_list.append(parse_rhs_one())
        while self.accept("COMMA"):
            rhs_list.append(parse_rhs_one())

        if len(lhs_list) == 1 and len(rhs_list) == 1:
            return Assign(lhs_list[0], rhs_list[0])

        if len(lhs_list) != len(rhs_list):
            raise ParseError(
                "Lists on the left and right of '=' in multiple assignment must have the same length",
                self.peek()
            )

        return MultiAssign(lhs_list, rhs_list)

    def parse_lhs(self) -> Lhs:
        if self.accept("STAR"):
            base = self.parse_aprimary()
            return LhsDeref(base)
        node = self.parse_aprimary()
        if isinstance(node, AIdent):
            return LhsIdent(node.name)
        if isinstance(node, AField):
            return LhsField(node.base, node.field)
        if isinstance(node, AIndex):
            return LhsIndex(node.base, node.index)
        raise ParseError("Left side must be ident, field, index or deref", self.peek())

    def parse_if_stmt(self) -> IfStmt:
        self.expect("IF")
        cond = self.parse_bexpr()
        then = self.parse_block()
        els = None
        if self.accept("ELSE"):
            els = self.parse_block()
        return IfStmt(cond, then, els)

    def parse_while_stmt(self) -> WhileStmt:
        self.expect("WHILE")
        cond = self.parse_bexpr()
        body = self.parse_block()
        return WhileStmt(cond, body)

    def parse_for_stmt(self) -> WhileStmt:
        self.expect("FOR")
        cond = self.parse_bexpr()
        body = self.parse_block()
        return WhileStmt(cond, body)

    def parse_return_stmt_optsemi(self) -> ReturnStmt:
        self.expect("RETURN")
        if self._lookahead_has_bool({"SEMI", "RBRACE"}):
            raise ParseError(
                "Boolean/relational operators are not allowed inside arithmetic expressions; "
                "boolean expressions are only valid in if/while",
                self.peek()
            )
        expr = self.parse_aexpr()
        if self.peek().typ == "SEMI":
            self.expect("SEMI")
        elif self.peek().typ != "RBRACE":
            raise ParseError("Expected ';' or '}' after return", self.peek())
        return ReturnStmt(expr)

    # ========================= Calls =========================

    def parse_call(self) -> Call:
        name = self.expect("IDENT").val
        self.expect("LPAREN")
        args: List[Arg] = []
        if self.peek().typ != "RPAREN":
            args.append(self.parse_arg())
            while self.accept("COMMA"):
                args.append(self.parse_arg())
        self.expect("RPAREN")
        return Call(name, args)

    def parse_arg(self) -> Arg:
        if self._lookahead_has_bool({"COMMA", "RPAREN"}):
            raise ParseError(
                "Boolean expressions are not allowed as arguments (only AExpr)",
                self.peek()
            )
        expr = self.parse_aexpr()
        return Arg(expr)

    # ====================== Boolean expr ======================

    def parse_bexpr(self) -> BExpr:
        left = self.parse_band()
        while self.accept("OROR"):
            right = self.parse_band()
            left = BBinary("||", left, right)
        return left

    def parse_band(self) -> BExpr:
        left = self.parse_bnot()
        while self.accept("ANDAND"):
            right = self.parse_bnot()
            left = BBinary("&&", left, right)
        return left

    def parse_bnot(self) -> BExpr:
        if self.accept("BANG"):
            return BUnary("!", self.parse_bnot())
        return self.parse_batom()

    def parse_batom(self) -> BExpr:
        if self.accept("LPAREN"):
            inner = self.parse_bexpr()
            self.expect("RPAREN")
            return BGroup(inner)
        if self.peek().typ in {"TRUE", "FALSE"}:
            t = self.accept("TRUE") or self.accept("FALSE")
            return BBool(t.typ == "TRUE")
        left = self.parse_aexpr()
        if self.peek().typ in {"EQEQ", "NEQ", "LT", "GT", "LE", "GE"}:
            op = self.expect(self.peek().typ).val
            right = self.parse_aexpr()
            return BRel(op, left, right)
        raise ParseError("Expected boolean atom (rel/true/false/(...))", self.peek())

    # ====================== AExpr ======================

    def parse_aexpr(self) -> AExpr:
        left = self.parse_mul()
        while self.peek().typ in {"PLUS", "MINUS", "BAR", "TILDE"}:
            op = self.expect(self.peek().typ).val
            right = self.parse_mul()
            left = ABinary(op, left, right)
        return left

    def parse_mul(self) -> AExpr:
        left = self.parse_unary()
        while self.peek().typ in {"STAR", "SLASH", "PERCENT", "AMP"}:
            op = self.expect(self.peek().typ).val
            right = self.parse_unary()
            left = ABinary(op, left, right)
        return left

    def parse_unary(self) -> AExpr:
        if self.peek().typ in {"MINUS", "STAR", "AMP"}:
            op = self.expect(self.peek().typ).val
            expr = self.parse_unary()
            return AUnary(op, expr)
        return self.parse_aprimary()

    def parse_primary_atom(self) -> APrimary:
        if self.peek().typ in {"INT_T", "CHAR_T"} and self.peek(1).typ == "LPAREN":
            ttok = self.peek()
            self.pos += 1
            self.expect("LPAREN")
            inner = self.parse_aexpr()
            self.expect("RPAREN")
            return ACast(TypeName(ttok.val), inner)

        if self.peek().typ == "IDENT":
            if self.peek(1).typ == "LPAREN":
                call = self.parse_call()
                return ACall(call)
            return AIdent(self.expect("IDENT").val)

        if self.peek().typ == "INT":
            return AInt(int(self.expect("INT").val))

        if self.peek().typ == "NIL":
            self.expect("NIL")
            return ANil()

        if self.accept("LPAREN"):
            inner = self.parse_aexpr()
            self.expect("RPAREN")
            return AGroup(inner)

        raise ParseError("Expected primary", self.peek())

    def parse_aprimary(self) -> APrimary:
        node: APrimary = self.parse_primary_atom()

        while True:
            if self.peek().typ == "DOT":
                if self.peek(1).typ == "LPAREN":
                    self.expect("DOT")
                    self.expect("LPAREN")
                    if self.peek().typ in {"INT_T", "CHAR_T"}:
                        tnode = TypeName(self.peek().val)
                        self.pos += 1
                    else:
                        tnode = TypeName(self.expect("IDENT").val)
                    self.expect("RPAREN")
                    node = ADowncast(node, tnode)
                    continue
                else:
                    self.expect("DOT")
                    fld = self.expect("IDENT").val
                    node = AField(node, fld)
                    continue

            if self.accept("LBRACK"):
                idx = self.parse_aexpr()
                self.expect("RBRACK")
                node = AIndex(node, idx)
                continue
            break

        return node


# =========================== SEMANTIC CHECKS ===========================

class SemError(RuntimeError): ...


class UnknownVar(SemError): ...


class UnknownField(SemError): ...


class UnknownFunc(SemError): ...


class UnknownType(SemError): ...


class ArgNumberMismatch(SemError): ...


class BadAddressInit(SemError): ...


class BadManagedBase(SemError): ...


class BadFieldBase(SemError): ...


class TypeMismatch(SemError): ...


class NotLValue(SemError): ...


class BadUnary(SemError): ...


class BadIndex(SemError): ...


class DuplicateFieldName(SemError): ...


class MethodConflict(SemError): ...


class BadWeakBase(SemError): ...


def check_program_semantics(p: Program) -> List[str]:
    warnings: List[str] = []

    current_func: Optional[str] = None
    managed_return_funcs: set[str] = set()
    unsafe_funcs: set[str] = set()

    def t_int():
        return TypeName("int")

    def t_char():
        return TypeName("char")

    def is_same_type(a: TypeNode, b: TypeNode) -> bool:
        if type(a) is not type(b):
            return False
        if isinstance(a, TypeName):
            return a.name == b.name
        if isinstance(a, (PtrType, ManagedPtrType)):
            return is_same_type(a.base, b.base)
        if isinstance(a, SliceType):
            return is_same_type(a.base, b.base)
        if isinstance(a, ArrayType):
            return is_same_type(a.base, b.base)
        if isinstance(a, FuncType):
            if not isinstance(b, FuncType):
                return False
            if len(a.params) != len(b.params):
                return False
            if not is_same_type(a.ret, b.ret):
                return False
            return all(is_same_type(pa, pb) for pa, pb in zip(a.params, b.params))
        if isinstance(a, StructType):
            return a is b
        if isinstance(a, ClassType):
            return a is b
        if isinstance(a, DynVarType):
            return a is b
        return False

    def is_int_like(t: TypeNode) -> bool:
        return isinstance(t, TypeName) and t.name == "int"

    def is_char(t: TypeNode) -> bool:
        return isinstance(t, TypeName) and t.name == "char"

    def is_pointer(t: TypeNode) -> bool:
        return isinstance(t, (PtrType, ManagedPtrType))

    def base_after_ptrs(t: TypeNode) -> TypeNode:
        cur = t
        while isinstance(cur, (PtrType, ManagedPtrType)):
            cur = cur.base
        return cur

    def resolve_alias_sem(t: TypeNode) -> TypeNode:
        cur = t
        seen: set[str] = set()
        while isinstance(cur, TypeName) and cur.name in type_env:
            if cur.name in seen:
                break
            seen.add(cur.name)
            nxt = type_env[cur.name]
            if nxt is cur:
                break
            cur = nxt
        return cur

    def is_single_word_type(t: TypeNode) -> bool:
        tt = resolve_alias_sem(t)
        if isinstance(tt, TypeName) and tt.name in {"int", "char"}:
            return True
        if isinstance(tt, (PtrType, ManagedPtrType, SliceType, FuncType, WeakRefType, NilType)):
            return True
        return False

    def is_nil_compatible(dst: TypeNode) -> bool:
        t0 = dst
        if isinstance(t0, TypeName) and t0.name in type_env:
            t0 = type_env[t0.name]

        if isinstance(t0, (PtrType, ManagedPtrType, SliceType, WeakRefType)):
            return True
        return False

    def can_assign(dst: TypeNode, src: TypeNode) -> bool:
        if is_same_type(dst, src):
            return True

        ddst = resolve_alias_sem(dst)
        dsrc = resolve_alias_sem(src)

        if isinstance(src, NilType) and is_nil_compatible(dst):
            return True

        if is_int_like(dst) and is_char(src):
            return True

        if isinstance(ddst, SliceType) and isinstance(dsrc, ArrayType):
            if is_same_type(ddst.base, dsrc.base):
                return True

        def ptr_class_name(tt: TypeNode) -> Optional[str]:
            t0 = tt
            while isinstance(t0, (PtrType, ManagedPtrType)):
                t0 = t0.base
            if isinstance(t0, TypeName) and t0.name in type_env:
                base_def = resolve_alias_sem(t0)
                if isinstance(base_def, ClassType):
                    return t0.name
            return None

        dst_cls = ptr_class_name(dst)
        src_cls = ptr_class_name(src)
        if dst_cls and src_cls and dst_cls != src_cls and is_subclass(src_cls, dst_cls):
            return True

        return False

    def structlike_fields_of(t: TypeNode) -> Optional[Dict[str, TypeNode]]:
        t0 = base_after_ptrs(t)
        if isinstance(t0, TypeName) and t0.name in type_env:
            t0 = type_env[t0.name]

        if isinstance(t0, StructType):
            return {n: ty for n, ty in t0.fields}
        if isinstance(t0, ClassType):
            return {n: ty for n, ty in t0.fields}
        if isinstance(t0, DynVarType):
            return {n: ty for n, ty in t0.fields}
        return None

    def elem_type_of_indexed(t: TypeNode, where: str) -> TypeNode:
        t0 = t
        if isinstance(t0, TypeName) and t0.name in type_env:
            t0 = type_env[t0.name]
        if isinstance(t0, ArrayType):
            return t0.base
        if isinstance(t0, SliceType):
            return t0.base
        if isinstance(t0, (PtrType, ManagedPtrType)):
            b = t0.base
            if isinstance(b, TypeName) and b.name in type_env:
                b = type_env[b.name]
            if isinstance(b, (ArrayType, SliceType)):
                return b.base
        raise BadIndex(
            f"Индексирование допускается только по массиву/срезу (или указателю на них), нарушено в {where}"
        )

    type_env: Dict[str, TypeNode] = {"int": t_int(), "char": t_char()}
    for d in p.decls:
        if isinstance(d, TypeDecl):
            type_env[d.name] = d.typ

    dyn_names: set[str] = {
        n for n, tn in type_env.items() if isinstance(tn, DynVarType)
    }

    def is_managed_ref_type(tt: TypeNode) -> bool:
        while True:
            if isinstance(tt, ManagedPtrType):
                return True
            if isinstance(tt, TypeName):
                if tt.name in ("int", "char"):
                    return False
                base = type_env.get(tt.name)
                if base is None or base is tt:
                    return False
                tt = base
                continue
            return False

    def is_subclass(derived_name: str, base_name: str) -> bool:
        if derived_name == base_name:
            return True

        visited: set[str] = set()

        def dfs(name: str) -> bool:
            if name in visited:
                return False
            visited.add(name)
            t = type_env.get(name)
            if not isinstance(t, ClassType):
                return False
            for b in t.bases:
                if b == base_name or dfs(b):
                    return True
            return False

        return dfs(derived_name)

    def note_reserved_ident(name: str, where: str) -> None:
        if "__" in name:
            warnings.append(
                f"Идентификатор '{name}' в {where} содержит '__' и "
                f"зарезервирован для реализации"
            )

    for d in p.decls:
        if isinstance(d, ConstDecl):
            note_reserved_ident(d.name, "имени константы")

        elif isinstance(d, TypeDecl):
            note_reserved_ident(d.name, "имени типа")
            if isinstance(d.typ, (StructType, ClassType, DynVarType)):
                for fname, _ in d.typ.fields:
                    note_reserved_ident(fname, f"поле типа {d.name}")
            if isinstance(d.typ, ClassType):
                for m in d.typ.methods:
                    note_reserved_ident(m.name, f"метод класса {d.name}")
                    for pname, _ in m.params:
                        note_reserved_ident(
                            pname, f"параметр метода {d.name}.{m.name}"
                        )
                    for loc in m.body.locals:
                        note_reserved_ident(
                            loc.name, f"локальная переменная метода {d.name}.{m.name}"
                        )

        elif isinstance(d, VarDecl):
            note_reserved_ident(d.name, "глобальная переменная")

        elif isinstance(d, FuncDecl):
            note_reserved_ident(d.name, "функция")
            for pname, _ in d.params:
                note_reserved_ident(pname, f"параметр функции {d.name}")
            for loc in d.body.locals:
                note_reserved_ident(loc.name, f"локальная переменная функции {d.name}")

    # --- глобальные конфликты имён полей struct/class/dynvar и методов классов ---

    # Поля: одно и то же имя не может появиться ни в двух struct,
    # ни в двух class, ни в двух dynvar, ни между ними.
    field_owner: Dict[str, Tuple[str, str]] = {}  # имя_поля -> (kind, type_name)

    for d in p.decls:
        if isinstance(d, TypeDecl):
            if isinstance(d.typ, StructType):
                kind = "struct"
            elif isinstance(d.typ, ClassType):
                kind = "class"
            elif isinstance(d.typ, DynVarType):
                kind = "dynvar"
            else:
                continue
            for fname, _ in d.typ.fields:
                if fname in field_owner:
                    prev_kind, prev_owner = field_owner[fname]
                    raise DuplicateFieldName(
                        f"Конфликт имён полей между {prev_kind} {prev_owner} и {kind} {d.name}: поле '{fname}'"
                    )
                field_owner[fname] = (kind, d.name)

    # Методы: одинаковое имя метода в несвязанных классах запрещено.
    method_owner: Dict[str, str] = {}

    for d in p.decls:
        if isinstance(d, TypeDecl) and isinstance(d.typ, ClassType):
            clsname = d.name
            for m in d.typ.methods:
                if m.name in method_owner:
                    other = method_owner[m.name]
                    if not (is_subclass(clsname, other) or is_subclass(other, clsname)):
                        raise MethodConflict(
                            f"Конфликт имени метода '{m.name}' в несвязанных классах {other} и {clsname}"
                        )
                else:
                    method_owner[m.name] = clsname

    func_sig: Dict[str, Tuple[List[TypeNode], Optional[TypeNode]]] = {}
    for d in p.decls:
        if isinstance(d, FuncDecl):
            if d.name in {"init", "alloc"}:
                raise SemError("Функции 'init' и 'alloc' зарезервированы как встроенные")
            param_ts = [ty for _, ty in d.params]
            func_sig[d.name] = (param_ts, d.ret_type)
            if d.ret_type is not None and is_managed_ref_type(d.ret_type):
                managed_return_funcs.add(d.name)

    globals_env: Dict[str, TypeNode] = {
        d.name: d.typ for d in p.decls if isinstance(d, VarDecl)
    }

    const_names: set[str] = {
        d.name for d in p.decls if isinstance(d, ConstDecl)
    }

    def require_managed_base_is_dynvar_or_slice(mpt: ManagedPtrType, where: str) -> None:
        b = mpt.base
        b0 = resolve_alias_sem(b)
        ok = isinstance(b0, DynVarType)
        if not ok and isinstance(b0, TypeName) and b0.name in dyn_names:
            ok = True
        if not ok and isinstance(b0, SliceType):
            ok = True
        if not ok:
            raise BadManagedBase(
                f"Управляемая ссылка @ допускается только к dynvar или динамическим массивам ([]T), нарушено в {where}"
            )

    def require_weak_base_is_dynvar(wt: WeakRefType, where: str) -> None:
        b0 = resolve_alias_sem(wt.base)
        ok = isinstance(b0, DynVarType)
        if not ok and isinstance(b0, TypeName) and b0.name in dyn_names:
            ok = True
        if not ok:
            raise BadWeakBase(
                f"@weak допускается только к dynvar-типам, нарушено в {where}"
            )

    def walk_type(tn: TypeNode, visit) -> None:
        visit(tn)
        if isinstance(tn, (PtrType, ManagedPtrType, SliceType)):
            walk_type(tn.base, visit)
        elif isinstance(tn, ArrayType):
            walk_type(tn.base, visit)
        elif isinstance(tn, WeakRefType):
            walk_type(tn.base, visit)
        elif isinstance(tn, (StructType, ClassType, DynVarType)):
            for _, ft in tn.fields:
                walk_type(ft, visit)

    for d in p.decls:
        if isinstance(d, TypeDecl) and isinstance(d.typ, (StructType, ClassType)):
            owner = d.name
            for fname, fty in d.typ.fields:

                def _check(tt: TypeNode):
                    if isinstance(tt, (ManagedPtrType, WeakRefType)):
                        raise BadManagedBase(
                            f"В полях struct/class запрещены управляемые ссылки '@' и '@weak', "
                            f"нарушено в type {owner} field {fname}"
                        )

                walk_type(fty, _check)

        if isinstance(d, TypeDecl) and isinstance(d.typ, DynVarType):
            owner = d.name
            for fname, fty in d.typ.fields:

                def _check_dyn(tt: TypeNode):
                    if isinstance(tt, ManagedPtrType):
                        require_managed_base_is_dynvar_or_slice(
                            tt, f"type {owner} field {fname}"
                        )
                    if isinstance(tt, WeakRefType):
                        require_weak_base_is_dynvar(
                            tt, f"type {owner} field {fname}"
                        )

                walk_type(fty, _check_dyn)

    def is_pointer_like(t: TypeNode) -> bool:
        if isinstance(t, (PtrType, ManagedPtrType, WeakRefType)):
            return True
        if isinstance(t, (ArrayType, SliceType)):
            return is_pointer_like(t.base)
        if isinstance(t, FuncType):
            return True
        return False

    for d in p.decls:
        if isinstance(d, VarDecl) and d.init is not None:
            vals = d.init.values
            if any(isinstance(v, CAddr) for v in vals):
                if not is_pointer_like(d.typ):
                    raise BadAddressInit(
                        f"Глобальная переменная '{d.name}' инициализируется адресами, "
                        f"но её тип не указатель/массив/срез указателей/функций"
                    )
                for v in vals:
                    if isinstance(v, CAddr) and v.name not in func_sig:
                        raise BadAddressInit(
                            f"&{v.name}: неизвестная глобальная функция "
                            f"для адресной инициализации"
                        )

    for d in p.decls:
        if isinstance(d, VarDecl):

            def _check(tt: TypeNode):
                if isinstance(tt, ManagedPtrType):
                    require_managed_base_is_dynvar_or_slice(tt, f"var {d.name}")
                if isinstance(tt, WeakRefType):
                    require_weak_base_is_dynvar(tt, f"var {d.name}")

            walk_type(d.typ, _check)

    def type_to_str(t: TypeNode) -> str:
        if isinstance(t, TypeName):
            return t.name
        if isinstance(t, PtrType):
            return f"*{type_to_str(t.base)}"
        if isinstance(t, ManagedPtrType):
            return f"@{type_to_str(t.base)}"
        if isinstance(t, WeakRefType):
            return f"@weak {type_to_str(t.base)}"
        if isinstance(t, SliceType):
            return f"[]{type_to_str(t.base)}"
        if isinstance(t, ArrayType):
            return f"[N]{type_to_str(t.base)}"
        if isinstance(t, StructType):
            return "struct{...}"
        if isinstance(t, ClassType):
            return "class{...}"
        if isinstance(t, DynVarType):
            return "dynvar{...}"
        if isinstance(t, NilType):
            return "nil"
        if isinstance(t, FuncType):
            return "func(...)"
        return "<type>"

    def infer_aprimary(
            pn: APrimary,
            env: Dict[str, TypeNode],
            self_fields: Optional[Dict[str, TypeNode]],
    ) -> TypeNode:
        nonlocal current_func

        if isinstance(pn, AIdent):
            if pn.name in env:
                return env[pn.name]
            if pn.name in const_names:
                return t_int()
            if self_fields is not None and pn.name in self_fields:
                return self_fields[pn.name]
            if pn.name in func_sig:
                param_ts, ret_t = func_sig[pn.name]
                return FuncType(param_ts, ret_t or t_int())
            raise UnknownVar(f"Необъявленная переменная: {pn.name}")

        if isinstance(pn, AInt):
            return t_int()

        if isinstance(pn, AGroup):
            return infer_aexpr(pn.inner, env, self_fields)

        if isinstance(pn, ACall):
            name = pn.call.name

            # builtin init
            if name == "init":
                if len(pn.call.args) != 1:
                    raise ArgNumberMismatch("init: ожидается ровно 1 аргумент")

                arg_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)

                if not isinstance(arg_t, PtrType):
                    raise TypeMismatch(
                        "init ожидает аргумент типа *Class (указатель на переменную класса)"
                    )

                base = arg_t.base
                if isinstance(base, TypeName) and base.name in type_env:
                    base_def = type_env[base.name]
                else:
                    base_def = base

                if not isinstance(base_def, ClassType):
                    raise TypeMismatch(
                        "init ожидает указатель на переменную типа class"
                    )
                return t_int()

            # builtin alloc
            if name == "alloc":
                if len(pn.call.args) == 1:
                    arg_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)
                    if not isinstance(arg_t, PtrType):
                        raise TypeMismatch(
                            "alloc(&x): первый аргумент должен иметь тип указателя на переменную"
                        )
                    inner = resolve_alias_sem(arg_t.base)

                    if isinstance(inner, ManagedPtrType):
                        base = resolve_alias_sem(inner.base)
                        if not (
                                isinstance(base, DynVarType)
                                or (isinstance(base, TypeName) and base.name in dyn_names)
                        ):
                            raise TypeMismatch(
                                "alloc(&p): p должно иметь тип @DynVar"
                            )
                        return t_int()

                    if isinstance(inner, WeakRefType):
                        base = resolve_alias_sem(inner.base)
                        if not (
                                isinstance(base, DynVarType)
                                or (isinstance(base, TypeName) and base.name in dyn_names)
                        ):
                            raise TypeMismatch(
                                "alloc(&w): @weak допускается только для dynvar-типа"
                            )
                        return t_int()

                    raise TypeMismatch(
                        "alloc(&x): x должно иметь тип @DynVar или @weak DynVar"
                    )

                elif len(pn.call.args) == 2:
                    arg0_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)
                    arg1_t = infer_aexpr(pn.call.args[1].expr, env, self_fields)

                    if not isinstance(arg0_t, PtrType):
                        raise TypeMismatch("alloc(&a, n): первый аргумент должен быть указателем")
                    inner = resolve_alias_sem(arg0_t.base)
                    if not isinstance(inner, ManagedPtrType):
                        raise TypeMismatch("alloc(&a, n): a должно иметь тип @[]T")
                    base = resolve_alias_sem(inner.base)
                    if not isinstance(base, SliceType):
                        raise TypeMismatch("alloc(&a, n): a должно иметь тип @[]T")

                    if not (is_int_like(arg1_t) or is_char(arg1_t)):
                        raise TypeMismatch("alloc(&a, n): n должно иметь целочисленный тип")

                    return t_int()
                else:
                    raise ArgNumberMismatch("alloc: ожидается 1 или 2 аргумента")

            # weak_ref_write(w, r)
            if name == "weak_ref_write":
                if len(pn.call.args) != 2:
                    raise ArgNumberMismatch("weak_ref_write: ожидается 2 аргумента")
                w_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)
                r_t = infer_aexpr(pn.call.args[1].expr, env, self_fields)

                w_res = resolve_alias_sem(w_t)
                r_res = resolve_alias_sem(r_t)

                if not isinstance(w_res, WeakRefType):
                    raise TypeMismatch("weak_ref_write: первый аргумент должен иметь тип @weak D")

                if not isinstance(r_res, ManagedPtrType):
                    raise TypeMismatch("weak_ref_write: второй аргумент должен иметь тип @D")

                if not is_same_type(w_res.base, r_res.base):
                    raise TypeMismatch("weak_ref_write: типы D в @weak D и @D должны совпадать")

                return t_int()

            # weak_ref_read(r, w)  OR  weak_ref_read(&r, w)
            if name == "weak_ref_read":
                if len(pn.call.args) != 2:
                    raise ArgNumberMismatch("weak_ref_read: ожидается 2 аргумента")

                r_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)
                w_t = infer_aexpr(pn.call.args[1].expr, env, self_fields)

                r_res = resolve_alias_sem(r_t)
                w_res = resolve_alias_sem(w_t)

                if not isinstance(w_res, WeakRefType):
                    raise TypeMismatch("weak_ref_read: второй аргумент должен иметь тип @weak D")

                # допускаем r : @D  ИЛИ  r : *(@D)
                target_managed: Optional[ManagedPtrType] = None

                if isinstance(r_res, ManagedPtrType):
                    target_managed = r_res
                elif isinstance(r_res, PtrType):
                    inner = resolve_alias_sem(r_res.base)
                    if isinstance(inner, ManagedPtrType):
                        target_managed = inner

                if target_managed is None:
                    raise TypeMismatch("weak_ref_read: первый аргумент должен иметь тип @D или *(@D)")

                if not is_same_type(w_res.base, target_managed.base):
                    raise TypeMismatch("weak_ref_read: типы D в @weak D и @D должны совпадать")

                return t_int()

            # add_finalizer(p, f)
            if name == "add_finalizer":
                if len(pn.call.args) != 2:
                    raise ArgNumberMismatch("add_finalizer: ожидается 2 аргумента")
                p_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)
                f_t = infer_aexpr(pn.call.args[1].expr, env, self_fields)

                p_res = resolve_alias_sem(p_t)
                f_res = resolve_alias_sem(f_t)

                if not isinstance(p_res, ManagedPtrType):
                    raise TypeMismatch("add_finalizer: первый аргумент должен иметь тип @D")

                if not isinstance(f_res, FuncType):
                    raise TypeMismatch("add_finalizer: второй аргумент должен иметь тип func(@D)")

                if len(f_res.params) != 1:
                    raise TypeMismatch("add_finalizer: функция должна принимать ровно один аргумент")

                if not is_same_type(f_res.params[0], p_res):
                    raise TypeMismatch(
                        "add_finalizer: тип аргумента функции должен совпадать с типом первой переменной")

                return t_int()

            # cast через имя типа в type_env
            if name in type_env and len(pn.call.args) == 1:
                target = type_env[name]
                src_t = infer_aexpr(pn.call.args[0].expr, env, self_fields)
                if not (
                        (is_int_like(target) and (is_int_like(src_t) or is_char(src_t)))
                        or (is_char(target) and (is_int_like(src_t) or is_char(src_t)))
                ):
                    raise TypeMismatch(f"Недопустимое приведение к {name}")
                return target

            def check_call_sig(param_ts: List[TypeNode],
                               ret_t: Optional[TypeNode]) -> TypeNode:
                if len(param_ts) != len(pn.call.args):
                    raise ArgNumberMismatch(
                        f"{name}: ожидалось {len(param_ts)} арг., "
                        f"получено {len(pn.call.args)}"
                    )

                for formal_t, arg in zip(param_ts, pn.call.args):
                    actual_t = infer_aexpr(arg.expr, env, self_fields)
                    if not can_assign(formal_t, actual_t):
                        raise TypeMismatch(
                            f"Несовместимый тип аргумента для {name}: "
                            f"ожидалось {type_to_str(formal_t)}, "
                            f"получено {type_to_str(actual_t)}"
                        )

                    if (
                            current_func is not None
                            and isinstance(arg.expr, ACall)
                            and arg.expr.call.name in managed_return_funcs
                    ):
                        unsafe_funcs.add(current_func)

                return ret_t or t_int()

            if name in func_sig:
                params_t, ret_t = func_sig[name]
                return check_call_sig(params_t, ret_t)

            var_t: Optional[TypeNode] = env.get(name)
            if var_t is None and self_fields is not None:
                var_t = self_fields.get(name)

            if isinstance(var_t, FuncType):
                params_t = var_t.params
                ret_t = var_t.ret
                return check_call_sig(params_t, ret_t)

            raise UnknownFunc(f"Неизвестная функция: {name}")

        if isinstance(pn, ACast):
            target_t = pn.target
            src_t = infer_aexpr(pn.expr, env, self_fields)
            if is_same_type(target_t, src_t):
                return target_t
            if (
                    is_int_like(target_t)
                    and (is_int_like(src_t) or is_char(src_t))
            ) or (
                    is_char(target_t)
                    and (is_int_like(src_t) or is_char(src_t))
            ):
                return target_t
            raise TypeMismatch(
                f"Недопустимое приведение к {type_to_str(target_t)} "
                f"из {type_to_str(src_t)}"
            )

        if isinstance(pn, AField):
            base_t = infer_aprimary(pn.base, env, self_fields)
            fields = structlike_fields_of(base_t)
            if fields is None:
                raise BadFieldBase(
                    "Доступ к полю возможен только у struct/class/dynvar "
                    "(или указателя на них)"
                )
            if pn.field not in fields:
                raise UnknownField(f"Неизвестное поле: {pn.field}")
            return fields[pn.field]

        if isinstance(pn, AIndex):
            base_t = infer_aprimary(pn.base, env, self_fields)
            idx_t = infer_aexpr(pn.index, env, self_fields)
            if not is_int_like(idx_t) and not is_char(idx_t):
                raise BadIndex("Индекс должен иметь целочисленный тип")
            return elem_type_of_indexed(base_t, "AIndex")

        if isinstance(pn, ANil):
            return NilType()

        if isinstance(pn, ADowncast):
            base_t = infer_aprimary(pn.base, env, self_fields)
            if not is_pointer(base_t):
                raise TypeMismatch(
                    "Нисходящее приведение .(T) допускается только от указателя на class"
                )

            inner = base_after_ptrs(base_t)
            if not isinstance(inner, TypeName):
                raise TypeMismatch(
                    "Нисходящее приведение .(T) допускается только от указателя на class"
                )

            src_name = inner.name
            target_t = pn.target
            if not isinstance(target_t, TypeName):
                raise TypeMismatch(
                    "Нисходящее приведение .(T) возможно только к имени класса"
                )

            dst_name = target_t.name

            src_def = type_env.get(src_name)
            dst_def = type_env.get(dst_name)
            if not (isinstance(src_def, ClassType) and isinstance(dst_def, ClassType)):
                raise TypeMismatch(
                    "Нисходящее приведение .(T) возможно только между классами"
                )

            if not is_subclass(dst_name, src_name):
                raise TypeMismatch(f"Тип {dst_name} не является наследником {src_name}")

            def rebuild_ptr(orig: TypeNode, new_base: TypeNode) -> TypeNode:
                if isinstance(orig, PtrType):
                    return PtrType(rebuild_ptr(orig.base, new_base))
                if isinstance(orig, ManagedPtrType):
                    return ManagedPtrType(rebuild_ptr(orig.base, new_base))
                return new_base

            return rebuild_ptr(base_t, TypeName(dst_name))

        raise AssertionError("unreachable")

    def infer_aexpr(
            ax: AExpr,
            env: Dict[str, TypeNode],
            self_fields: Optional[Dict[str, TypeNode]],
    ) -> TypeNode:
        if isinstance(ax, ABinary):
            lt = infer_aexpr(ax.left, env, self_fields)
            rt = infer_aexpr(ax.right, env, self_fields)
            if (is_int_like(lt) or is_char(lt)) and (is_int_like(rt) or is_char(rt)):
                return t_int()
            raise TypeMismatch(
                "Арифметические/побитовые операции допустимы только над int/char"
            )

        if isinstance(ax, AUnary):
            if ax.op == "&":
                lv_t = infer_lvalue_type_of_expr(ax.expr, env, self_fields)
                return PtrType(lv_t)

            et = infer_aexpr(ax.expr, env, self_fields)

            if ax.op == "-":
                if is_int_like(et) or is_char(et):
                    return t_int()
                raise BadUnary("Унарный '-' допустим только над int/char")

            if ax.op == "*":
                et_resolved = resolve_alias_sem(et)
                if isinstance(et_resolved, WeakRefType):
                    return ManagedPtrType(et_resolved.base)
                if not is_pointer(et):
                    raise BadUnary("Разыменование '*' допустимо только от указателя")
                return base_after_ptrs(et)

            raise BadUnary(f"Недопустимый унарный оператор {ax.op}")

        return infer_aprimary(ax, env, self_fields)

    def infer_lvalue_type_of_expr(
            e: AExpr,
            env: Dict[str, TypeNode],
            self_fields: Optional[Dict[str, TypeNode]],
    ) -> TypeNode:
        if isinstance(e, APrimary):
            if isinstance(e, AIdent):
                if e.name in env:
                    return env[e.name]
                if self_fields is not None and e.name in self_fields:
                    return self_fields[e.name]
                if e.name in func_sig:
                    param_ts, ret_t = func_sig[e.name]
                    return FuncType(param_ts, ret_t or t_int())
                raise NotLValue(f"{e.name} не объявлена")
            if isinstance(e, AField):
                bt = infer_aprimary(e.base, env, self_fields)
                flds = structlike_fields_of(bt)
                if flds is None or e.field not in flds:
                    raise NotLValue("Нельзя брать адрес не-поля")
                return flds[e.field]
            if isinstance(e, AIndex):
                bt = infer_aprimary(e.base, env, self_fields)
                return elem_type_of_indexed(bt, "addr-of index")
            if isinstance(e, ACall):
                raise NotLValue("Результат вызова — не lvalue")

        if isinstance(e, AUnary) and e.op == "*":
            pt = infer_aexpr(e.expr, env, self_fields)
            if not is_pointer(pt):
                raise NotLValue("Разыменование не-указателя — не lvalue")
            return base_after_ptrs(pt)

        raise NotLValue("Ожидалось lvalue для оператора '&'")

    def build_base_env(
            params: List[Tuple[str, TypeNode]],
            locals_: List[LocalVarDecl]
    ) -> Dict[str, TypeNode]:
        env: Dict[str, TypeNode] = {}
        for n, ty in params:
            env[n] = ty
        for loc in locals_:

            def _chk(tt: TypeNode):
                if isinstance(tt, ManagedPtrType):
                    require_managed_base_is_dynvar_or_slice(tt, f"local var {loc.name}")
                if isinstance(tt, WeakRefType):
                    require_weak_base_is_dynvar(tt, f"local var {loc.name}")

            walk_type(loc.typ, _chk)
            env[loc.name] = loc.typ

        env = {**globals_env, **env}
        for cn in const_names:
            env.setdefault(cn, t_int())
        return env

    def check_stmt_body(
            body: Body,
            env: Dict[str, TypeNode],
            self_fields: Optional[Dict[str, TypeNode]],
            ret_type: Optional[TypeNode],
            func_name: Optional[str],
    ) -> None:
        nonlocal current_func
        saved = current_func
        current_func = func_name

        def check_b(b: BExpr):
            if isinstance(b, BBool):
                return
            if isinstance(b, BUnary):
                check_b(b.expr)
                return
            if isinstance(b, BBinary):
                check_b(b.left)
                check_b(b.right)
                return
            if isinstance(b, BRel):
                infer_aexpr(b.left, env, self_fields)
                infer_aexpr(b.right, env, self_fields)
                return
            if isinstance(b, BGroup):
                check_b(b.inner)
                return

        def check_single_assign(lhs: Lhs, rhs: AExpr) -> None:
            if isinstance(lhs, LhsIdent):
                if lhs.name not in env:
                    raise UnknownVar(
                        f"Необъявленная переменная (LHS): {lhs.name}"
                    )
                lhs_t = env[lhs.name]
            elif isinstance(lhs, LhsField):
                bt = infer_aprimary(lhs.base, env, self_fields)
                flds = structlike_fields_of(bt)
                if flds is None:
                    raise BadFieldBase(
                        "Присваивание в поле допускается только у "
                        "struct/class/dynvar (или указателя на них)"
                    )
                if lhs.field not in flds:
                    raise UnknownField(
                        f"Неизвестное поле (LHS): {lhs.field}"
                    )
                lhs_t = flds[lhs.field]
            elif isinstance(lhs, LhsIndex):
                bt = infer_aprimary(lhs.base, env, self_fields)
                lhs_t = elem_type_of_indexed(bt, "assign")
            elif isinstance(lhs, LhsDeref):
                bt = infer_aprimary(lhs.base, env, self_fields)
                bt_res = resolve_alias_sem(bt)
                if isinstance(bt_res, WeakRefType):
                    lhs_t = ManagedPtrType(bt_res.base)
                else:
                    if not is_pointer(bt):
                        raise BadUnary(
                            "Присваивание через разыменование доступно только для указателей"
                        )
                    lhs_t = base_after_ptrs(bt)
            else:
                raise AssertionError("unknown LHS")

            rhs_t = infer_aexpr(rhs, env, self_fields)

            lhs_base = resolve_alias_sem(lhs_t)
            rhs_base = resolve_alias_sem(rhs_t)
            if (isinstance(lhs_base, (StructType, ClassType, DynVarType)) and
                    isinstance(rhs_base, (StructType, ClassType, DynVarType)) and
                    lhs_base is not rhs_base):
                raise TypeMismatch(
                    f"Нельзя присвоить значение типа {type_to_str(rhs_t)} "
                    f"переменной типа {type_to_str(lhs_t)}: "
                    "структурные, классовые и dynvar-типы с разными именами "
                    "считаются различными"
                )

            if not is_single_word_type(lhs_t):
                raise TypeMismatch(
                    "Присваивание оператором '=' допускается только для значений "
                    "размером в одно машинное слово (int, char, указатели, "
                    "управляемые ссылки, срезы, указатели на функции). "
                    f"Тип слева: {type_to_str(lhs_t)}"
                )

            if not can_assign(lhs_t, rhs_t):
                raise TypeMismatch(
                    f"Несовместимые типы присваивания: {type_to_str(lhs_t)} "
                    f"= {type_to_str(rhs_t)} "
                    "(разрешено только точное совпадение или char->int; "
                    "для указателей на классы допускается upcast *Derived->*Base)"
                )

        try:
            for st in body.stmts:
                if isinstance(st, Assign):
                    check_single_assign(st.lhs, st.rhs)

                elif isinstance(st, MultiAssign):
                    for lhs, rhs in zip(st.lhs_list, st.rhs_list):
                        check_single_assign(lhs, rhs)

                elif isinstance(st, ExprStmt):
                    _ = infer_aprimary(ACall(st.call), env, self_fields)

                elif isinstance(st, ReturnStmt):
                    if ret_type is None:
                        infer_aexpr(st.expr, env, self_fields)
                    else:
                        et = infer_aexpr(st.expr, env, self_fields)
                        if not can_assign(ret_type, et):
                            raise TypeMismatch(
                                f"Несовместимый тип возврата: ожидалось "
                                f"{type_to_str(ret_type)}, "
                                f"получено {type_to_str(et)}"
                            )

                elif isinstance(st, IfStmt):
                    check_b(st.cond)
                    check_stmt_body(
                        Body([], st.then.stmts), dict(env), self_fields, ret_type, func_name
                    )
                    if st.els:
                        check_stmt_body(
                            Body([], st.els.stmts),
                            dict(env),
                            self_fields,
                            ret_type,
                            func_name,
                        )

                elif isinstance(st, WhileStmt):
                    check_b(st.cond)
                    check_stmt_body(
                        Body([], st.body.stmts), dict(env), self_fields, ret_type, func_name
                    )

                elif isinstance(st, Block):
                    check_stmt_body(
                        Body([], st.stmts), dict(env), self_fields, ret_type, func_name
                    )
        finally:
            current_func = saved

    # --- методы классов ---

    for d in p.decls:
        if isinstance(d, TypeDecl) and isinstance(d.typ, ClassType):
            cls = d.typ
            self_fields = {n: ty for n, ty in cls.fields}
            for m in cls.methods:
                env = build_base_env(m.params, m.body.locals)
                check_stmt_body(m.body, env, self_fields, m.ret_type, f"{d.name}.{m.name}")

    # --- функции верхнего уровня ---

    for d in p.decls:
        if isinstance(d, FuncDecl):
            env = build_base_env(d.params, d.body.locals)
            check_stmt_body(d.body, env, None, d.ret_type, d.name)

    for fname in sorted(unsafe_funcs):
        warnings.append(
            f"Функция {fname} использует результат функции, возвращающей управляемую ссылку, "
            f"не сохраняя его в переменную перед передачей как аргумент — возможна утечка памяти"
        )

    return warnings


# ============================== DEBUG =============================

def summarize_ast(p: Program) -> str:
    lines = [f"package {p.package}"]
    for d in p.decls:
        if isinstance(d, ConstDecl):
            lines.append(f"const {d.name} = <const>")
        elif isinstance(d, TypeDecl):
            lines.append(f"type {d.name} = <type>")
        elif isinstance(d, VarDecl):
            lines.append(f"var {d.name} : <type>")
        elif isinstance(d, FuncDecl):
            params = ", ".join(f"{n}:<t>" for n, _ in d.params)
            ret = ":<t>" if d.ret_type else ""
            lines.append(f"func {d.name}({params}){ret} {{...}}")
    return "\n".join(lines)


# =========================== CODEGEN ============================

@dataclass
class CodegenContext:
    type_env: Dict[str, TypeNode]
    type_decls: Dict[str, TypeDecl]
    globals: Dict[str, TypeNode]
    classes: Dict[str, ClassType]
    dynvars: Set[str]
    funcs: Dict[str, FuncDecl]


def build_codegen_context(p: Program) -> CodegenContext:
    type_env: Dict[str, TypeNode] = {
        "int": TypeName("int"),
        "char": TypeName("char"),
    }
    type_decls: Dict[str, TypeDecl] = {}
    classes: Dict[str, ClassType] = {}
    dynvars: Set[str] = set()

    for d in p.decls:
        if isinstance(d, TypeDecl):
            type_env[d.name] = d.typ
            type_decls[d.name] = d
            if isinstance(d.typ, ClassType):
                classes[d.name] = d.typ
            if isinstance(d.typ, DynVarType):
                dynvars.add(d.name)

    globals_env: Dict[str, TypeNode] = {}
    funcs: Dict[str, FuncDecl] = {}
    for d in p.decls:
        if isinstance(d, VarDecl):
            globals_env[d.name] = d.typ
        if isinstance(d, FuncDecl):
            funcs[d.name] = d

    return CodegenContext(
        type_env=type_env,
        type_decls=type_decls,
        globals=globals_env,
        classes=classes,
        dynvars=dynvars,
        funcs=funcs,
    )


def resolve_alias(t: TypeNode, ctx: CodegenContext) -> TypeNode:
    seen: Set[str] = set()
    cur = t
    while isinstance(cur, TypeName) and cur.name in ctx.type_env:
        if cur.name in seen:
            break
        seen.add(cur.name)
        next_t = ctx.type_env[cur.name]
        if next_t is cur:
            break
        cur = next_t
    return cur


def is_managed_type(t: TypeNode, ctx: CodegenContext) -> bool:
    t0 = resolve_alias(t, ctx)
    if isinstance(t0, ManagedPtrType):
        return True
    if isinstance(t0, WeakRefType):
        return True
    return False


def array_len_to_str(clen: ConstLen) -> str:
    if clen.value is not None:
        return str(clen.value)
    if clen.name is not None:
        return clen.name
    return "1"


def class_name_of_pointer(t: TypeNode, ctx: CodegenContext) -> Optional[str]:
    cur = t
    while isinstance(cur, (PtrType, ManagedPtrType)):
        cur = cur.base
    if isinstance(cur, TypeName) and cur.name in ctx.classes:
        return cur.name
    return None


def collect_class_fields(name: str, ctx: CodegenContext, visited=None) -> List[Tuple[str, TypeNode]]:
    if visited is None:
        visited = set()
    if name in visited:
        return []
    visited.add(name)
    t = ctx.type_env.get(name)
    if not isinstance(t, ClassType):
        return []
    fields: List[Tuple[str, TypeNode]] = []
    for b in t.bases:
        fields.extend(collect_class_fields(b, ctx, visited))
    fields.extend(t.fields)
    return fields


def structlike_fields_of_type(t: TypeNode, ctx: CodegenContext) -> Optional[Dict[str, TypeNode]]:
    cur = resolve_alias(t, ctx)
    while isinstance(cur, (PtrType, ManagedPtrType)):
        cur = resolve_alias(cur.base, ctx)

    if isinstance(cur, StructType):
        return {n: ty for n, ty in cur.fields}
    if isinstance(cur, DynVarType):
        return {n: ty for n, ty in cur.fields}
    if isinstance(cur, ClassType):
        for name, td in ctx.type_decls.items():
            if td.typ is cur:
                all_fields = collect_class_fields(name, ctx)
                return {n: ty for n, ty in all_fields}
        return {n: ty for n, ty in cur.fields}
    return None


def same_dyn_base(a: TypeNode, b: TypeNode, ctx: CodegenContext) -> bool:
    return resolve_alias(a, ctx) is resolve_alias(b, ctx)


def is_subclass(derived_name: str, base_name: str, ctx: CodegenContext) -> bool:
    if derived_name == base_name:
        return True

    visited: Set[str] = set()

    def dfs(name: str) -> bool:
        if name in visited:
            return False
        visited.add(name)
        t = ctx.type_env.get(name)
        if not isinstance(t, ClassType):
            return False
        for b in t.bases:
            if b == base_name or dfs(b):
                return True
        return False

    return dfs(derived_name)


def is_dynamic_array_ref_type(t: TypeNode, ctx: CodegenContext) -> bool:
    t0 = resolve_alias(t, ctx)
    if isinstance(t0, ManagedPtrType):
        base = resolve_alias(t0.base, ctx)
        return isinstance(base, SliceType)
    return False


def get_aprimary_type(p: APrimary,
                      env: Dict[str, TypeNode],
                      self_fields: Optional[Dict[str, TypeNode]],
                      ctx: CodegenContext) -> Optional[TypeNode]:
    if isinstance(p, AIdent):
        return lookup_var_type(p.name, env, self_fields, ctx)
    if isinstance(p, AField):
        bt = get_aprimary_type(p.base, env, self_fields, ctx)
        if bt is None:
            return None
        flds = structlike_fields_of_type(bt, ctx)
        if flds and p.field in flds:
            return flds[p.field]
        return None
    if isinstance(p, AIndex):
        bt = get_aprimary_type(p.base, env, self_fields, ctx)
        if bt is None:
            return None
        t0 = resolve_alias(bt, ctx)
        if isinstance(t0, ArrayType):
            return t0.base
        if isinstance(t0, SliceType):
            return t0.base
        if isinstance(t0, (PtrType, ManagedPtrType)):
            b = resolve_alias(t0.base, ctx)
            if isinstance(b, (ArrayType, SliceType)):
                return b.base
        return None
    return None


def emit_const_expr(e: ConstExpr) -> str:
    if isinstance(e, CInt):
        return str(e.value)
    if isinstance(e, CName):
        return e.name
    if isinstance(e, CAddr):
        return e.name
    raise RuntimeError("unsupported ConstExpr kind in codegen")


def emit_const_decl(d: ConstDecl) -> str:
    return f"(const {d.name} \"=\" {emit_const_expr(d.expr)})"


def emit_struct_decl(name: str, st: StructType, ctx: CodegenContext) -> str:
    lines = [f"(struct {name}"]
    for fname, _fty in st.fields:
        lines.append(f"  ({fname} 1)")
    lines.append(")")
    return "\n".join(lines)


def emit_dynvar_decl(name: str, dv: DynVarType, ctx: CodegenContext) -> str:
    refs: List[str] = []
    vals: List[str] = []

    for fname, fty in dv.fields:
        if is_managed_type(fty, ctx):
            refs.append(fname)
        else:
            vals.append(fname)

    lines = [f"(dynvar {name}"]
    if refs:
        lines.append("  (refs " + " ".join(refs) + ")")
    for fname in vals:
        lines.append(f"  ({fname} 1)")
    lines.append(")")
    return "\n".join(lines)


def emit_method_inside_class(class_name: str, m: MethodDecl, ctx: CodegenContext) -> str:
    env, self_fields = build_method_env(class_name, m, ctx)
    param_names = [name for name, _ in m.params]
    header = f"  (method {m.name} ({' '.join(param_names)})"
    lines: List[str] = [header]
    indent = "    "

    var_line, init_stmts = emit_locals_and_inits(m.body.locals, ctx)
    if var_line:
        lines.append(indent + var_line)
    for s in init_stmts:
        lines.append(indent + s)

    for st in m.body.stmts:
        lines.extend(emit_stmt_lines(st, env, self_fields, ctx, indent, m.ret_type))

    lines.append("  )")
    return "\n".join(lines)


def emit_class_decl(name: str, ct: ClassType, ctx: CodegenContext) -> str:
    bases = ct.bases or []
    if bases:
        header = f"(class {name} ({' '.join(bases)})"
    else:
        header = f"(class {name} ()"
    lines: List[str] = [header]

    if ct.fields:
        lines.append("  (fields")
        for fname, _fty in ct.fields:
            lines.append(f"    ({fname} 1)")
        lines.append("  )")

    for m in ct.methods:
        lines.extend(emit_method_inside_class(name, m, ctx).splitlines())

    lines.append(")")
    return "\n".join(lines)


def emit_type_decl(d: TypeDecl, ctx: CodegenContext) -> str:
    t = d.typ
    if isinstance(t, StructType):
        return emit_struct_decl(d.name, t, ctx)
    if isinstance(t, DynVarType):
        return emit_dynvar_decl(d.name, t, ctx)
    if isinstance(t, ClassType):
        return emit_class_decl(d.name, t, ctx)
    return ""


def slot_for_type(t: TypeNode, ctx: CodegenContext) -> str:
    t0 = resolve_alias(t, ctx)

    if isinstance(t0, ArrayType):
        return array_len_to_str(t0.length)

    if isinstance(t, TypeName):
        if t.name in ("int", "char"):
            return "1"
        base = ctx.type_env.get(t.name)
        if isinstance(base, (StructType, ClassType)):
            return t.name
        return "1"

    if isinstance(t0, (PtrType, SliceType, ManagedPtrType, WeakRefType)):
        return "1"

    return "1"


def emit_const_init(ci: ConstInit) -> str:
    return " ".join(emit_const_expr(v) for v in ci.values)


def emit_global_var(d: VarDecl, ctx: CodegenContext) -> str:
    t = d.typ
    if is_managed_type(t, ctx):
        return f"(refs {d.name})"

    slot = slot_for_type(t, ctx)
    if d.init is None:
        return f"(var {d.name} {slot})"
    else:
        init_code = emit_const_init(d.init)
        return f"(var {d.name} {slot} \"=\" {init_code})"


def emit_locals_and_inits(
        locals_: List[LocalVarDecl],
        ctx: CodegenContext,
) -> Tuple[Optional[str], List[str]]:
    if not locals_:
        return None, []

    managed_names: List[str] = []
    normal_entries: List[str] = []
    init_stmts: List[str] = []

    for loc in locals_:
        if is_managed_type(loc.typ, ctx):
            managed_names.append(loc.name)
        else:
            slot = slot_for_type(loc.typ, ctx)
            normal_entries.append(f"({loc.name} {slot})")

    for loc in locals_:
        if loc.init is not None and loc.init.values:
            v = loc.init.values[0]
            rhs = emit_const_expr(v)
            if is_managed_type(loc.typ, ctx):
                init_stmts.append(f'({loc.name} ":-" {rhs})')
            else:
                init_stmts.append(f'({loc.name} "=" {rhs})')

    entries: List[str] = []
    if managed_names:
        entries.append("(refs " + " ".join(managed_names) + ")")
    entries.extend(normal_entries)

    var_line = f"(var {' '.join(entries)})"
    return var_line, init_stmts


def build_func_env(fn_params: List[Tuple[str, TypeNode]],
                   locals_: List[LocalVarDecl],
                   ctx: CodegenContext) -> Dict[str, TypeNode]:
    env = dict(ctx.globals)
    for name, ty in fn_params:
        env[name] = ty
    for loc in locals_:
        env[loc.name] = loc.typ
    return env


def build_method_env(class_name: str,
                     m: MethodDecl,
                     ctx: CodegenContext) -> Tuple[Dict[str, TypeNode], Dict[str, TypeNode]]:
    env = build_func_env(m.params, m.body.locals, ctx)

    if m.params:
        recv_name, recv_type = m.params[0]
        if recv_name == "self":
            env.setdefault("this", recv_type)
        elif recv_name == "this":
            env.setdefault("self", recv_type)

    all_fields = collect_class_fields(class_name, ctx)
    self_fields = {n: ty for n, ty in all_fields}
    return env, self_fields


def lookup_var_type(name: str,
                    env: Dict[str, TypeNode],
                    self_fields: Optional[Dict[str, TypeNode]],
                    ctx: CodegenContext) -> Optional[TypeNode]:
    if name in env:
        return env[name]
    if self_fields and name in self_fields:
        return self_fields[name]
    return ctx.globals.get(name)


def emit_lvalue_addr(p: APrimary,
                     env: Dict[str, TypeNode],
                     self_fields: Optional[Dict[str, TypeNode]],
                     ctx: CodegenContext) -> str:
    if isinstance(p, AIdent):
        t = lookup_var_type(p.name, env, self_fields, ctx)
        if t is not None:
            t0 = resolve_alias(t, ctx)
            if isinstance(t0, SliceType):
                return f"(L {p.name})"
            if isinstance(t0, ManagedPtrType):
                return f"(L {p.name})"
        return p.name

    if isinstance(p, AField):
        base_addr = emit_lvalue_addr(p.base, env, self_fields, ctx)
        return f"({base_addr} \"+\" {p.field})"

    if isinstance(p, AIndex):
        idx = emit_aexpr(p.index, env, self_fields, ctx)
        base_t = get_aprimary_type(p.base, env, self_fields, ctx)

        if base_t is not None and is_dynamic_array_ref_type(base_t, ctx):
            base_val = emit_primary(p.base, env, self_fields, ctx)
            return f"({base_val} \"@\" {idx})"

        base_addr = emit_lvalue_addr(p.base, env, self_fields, ctx)
        return f"({base_addr} \"+\" {idx})"

    raise RuntimeError("unsupported lvalue address form")


def emit_primary(p: APrimary,
                 env: Dict[str, TypeNode],
                 self_fields: Optional[Dict[str, TypeNode]],
                 ctx: CodegenContext) -> str:
    if isinstance(p, AIdent):
        t = lookup_var_type(p.name, env, self_fields, ctx)
        if t is None and p.name in ctx.funcs:
            return p.name
        return f"(L {p.name})"

    if isinstance(p, AInt):
        return str(p.value)

    if isinstance(p, ANil):
        return "0"

    if isinstance(p, AGroup):
        return emit_aexpr(p.inner, env, self_fields, ctx)

    if isinstance(p, ACall):
        return emit_call_expr(p.call, env, self_fields, ctx)

    if isinstance(p, AField):
        addr = emit_lvalue_addr(p, env, self_fields, ctx)
        return f"(L {addr})"

    if isinstance(p, AIndex):
        addr = emit_lvalue_addr(p, env, self_fields, ctx)
        return f"(L {addr})"

    if isinstance(p, ACast):
        return emit_aexpr(p.expr, env, self_fields, ctx)

    if isinstance(p, ADowncast):
        base_expr = emit_primary(p.base, env, self_fields, ctx)
        src_cls = None
        if isinstance(p.base, AIdent):
            bt = lookup_var_type(p.base.name, env, self_fields, ctx)
            if bt is not None:
                src_cls = class_name_of_pointer(bt, ctx)
        src_cls_str = src_cls or "Base"
        if isinstance(p.target, TypeName):
            dst_name = p.target.name
        else:
            dst_name = "Derived"
        return f"(downcast {base_expr} from {src_cls_str} to {dst_name})"

    raise RuntimeError("unknown APrimary kind")


def emit_aexpr(e: AExpr,
               env: Dict[str, TypeNode],
               self_fields: Optional[Dict[str, TypeNode]],
               ctx: CodegenContext) -> str:
    if isinstance(e, ABinary):
        left = emit_aexpr(e.left, env, self_fields, ctx)
        right = emit_aexpr(e.right, env, self_fields, ctx)
        return f"({left} \"{e.op}\" {right})"

    elif isinstance(e, AUnary):
        if e.op == "-":
            inner = emit_aexpr(e.expr, env, self_fields, ctx)
            return f"(- {inner})"
        if e.op == "*":
            inner = emit_aexpr(e.expr, env, self_fields, ctx)
            return f"(* {inner})"
        if e.op == "&":
            if isinstance(e.expr, APrimary) and isinstance(e.expr, AIdent) and e.expr.name in ctx.funcs:
                return e.expr.name
            inner = emit_aexpr(e.expr, env, self_fields, ctx)
            return f"(& {inner})"
        raise RuntimeError(f"unsupported unary op {e.op}")

    elif isinstance(e, APrimary):
        return emit_primary(e, env, self_fields, ctx)
    raise RuntimeError("unknown AExpr kind")


def emit_bexpr(b: BExpr,
               env: Dict[str, TypeNode],
               self_fields: Optional[Dict[str, TypeNode]],
               ctx: CodegenContext) -> str:
    if isinstance(b, BBool):
        return "true" if b.value else "false"
    if isinstance(b, BUnary):
        inner = emit_bexpr(b.expr, env, self_fields, ctx)
        return f"(not {inner})"
    if isinstance(b, BBinary):
        left = emit_bexpr(b.left, env, self_fields, ctx)
        right = emit_bexpr(b.right, env, self_fields, ctx)
        op = "and" if b.op == "&&" else "or"
        return f"({left} {op} {right})"
    if isinstance(b, BRel):
        left = emit_aexpr(b.left, env, self_fields, ctx)
        right = emit_aexpr(b.right, env, self_fields, ctx)
        return f"({left} \"{b.op}\" {right})"
    if isinstance(b, BGroup):
        inner = emit_bexpr(b.inner, env, self_fields, ctx)
        return inner
    raise RuntimeError("unknown BExpr kind")


def emit_call_expr(c: Call,
                   env: Dict[str, TypeNode],
                   self_fields: Optional[Dict[str, TypeNode]],
                   ctx: CodegenContext) -> str:
    if c.name == "init" and len(c.args) == 1:
        arg = c.args[0].expr
        if isinstance(arg, AUnary) and arg.op == "&" and isinstance(arg.expr, AIdent):
            var_name = arg.expr.name
            var_t = env.get(var_name) or ctx.globals.get(var_name)
            cls_name = "C"
            if isinstance(var_t, TypeName):
                cls_name = var_t.name
            return f"(init {var_name} {cls_name})"

    if c.name == "weak_ref_write" and len(c.args) == 2:
        a0, a1 = c.args[0].expr, c.args[1].expr
        if isinstance(a0, AIdent) and isinstance(a1, AIdent):
            return f"(gc-weak-ref-write (L {a0.name}) (L {a1.name}))"

    if c.name == "weak_ref_read" and len(c.args) == 2:
        a0, a1 = c.args[0].expr, c.args[1].expr

        # новая форма: weak_ref_read(&r, w)
        if isinstance(a0, AUnary) and a0.op == "&" and isinstance(a0.expr, AIdent) and isinstance(a1, AIdent):
            return f"(gc-weak-ref-read {a0.expr.name} (L {a1.name}))"

        # старая форма weak_ref_read(r, w)
        if isinstance(a0, AIdent) and isinstance(a1, AIdent):
            return f"(gc-weak-ref-read {a0.name} (L {a1.name}))"

    if c.name == "add_finalizer" and len(c.args) == 2:
        a0, a1 = c.args[0].expr, c.args[1].expr
        if isinstance(a0, AIdent):
            f_expr = a1
            if isinstance(f_expr, AIdent) and f_expr.name in ctx.funcs:
                f_code = f_expr.name
            else:
                f_code = emit_aexpr(f_expr, env, self_fields, ctx)
            return f"(gc-add-finalizer (L {a0.name}) {f_code})"

    if c.name == "alloc":
        def dynvar_name_from_base(base: TypeNode) -> Optional[str]:
            base_res = resolve_alias(base, ctx)
            if isinstance(base_res, TypeName) and base_res.name in ctx.dynvars:
                return base_res.name
            if isinstance(base_res, DynVarType):
                for n, td in ctx.type_decls.items():
                    if td.typ is base_res:
                        return n
            return None

        if len(c.args) == 1:
            arg = c.args[0].expr
            if isinstance(arg, AUnary) and arg.op == "&" and isinstance(arg.expr, AIdent):
                var_name = arg.expr.name
                var_t = env.get(var_name) or ctx.globals.get(var_name)
                if var_t is not None:
                    t0 = resolve_alias(var_t, ctx)

                    if isinstance(t0, ManagedPtrType):
                        dn = dynvar_name_from_base(t0.base)
                        if dn is not None:
                            return f"(gc-alloc {var_name} {dn})"

                    if isinstance(t0, WeakRefType):
                        dn = dynvar_name_from_base(t0.base)
                        if dn is not None:
                            return f"(gc-alloc-weak-ref {var_name})"

        elif len(c.args) == 2:
            arg0, arg1 = c.args[0].expr, c.args[1].expr
            if isinstance(arg0, AUnary) and arg0.op == "&" and isinstance(arg0.expr, AIdent):
                var_name = arg0.expr.name
                var_t = env.get(var_name) or ctx.globals.get(var_name)
                if var_t is not None:
                    t0 = resolve_alias(var_t, ctx)
                    if isinstance(t0, ManagedPtrType):
                        base = resolve_alias(t0.base, ctx)
                        if isinstance(base, SliceType):
                            elem_t = base.base
                            len_code = emit_aexpr(arg1, env, self_fields, ctx)

                            elem_res = resolve_alias(elem_t, ctx)
                            is_ref_elem = False
                            if isinstance(elem_res, ManagedPtrType):
                                dn = dynvar_name_from_base(elem_res.base)
                                if dn is not None:
                                    is_ref_elem = True

                            if is_ref_elem:
                                return f"(gc-alloc-ref-array {var_name} {len_code})"
                            else:
                                slot = slot_for_type(elem_t, ctx)
                                if slot == "1":
                                    size_expr = len_code
                                else:
                                    size_expr = f"({len_code} \"*\" {slot})"
                                return f"(gc-alloc-val-array {var_name} {size_expr})"

    arg_strs = [emit_aexpr(a.expr, env, self_fields, ctx)
                for a in c.args]

    is_var_callee = (c.name in env) or (c.name in ctx.globals)
    if is_var_callee:
        callee = f"(L {c.name})"
    else:
        callee = c.name

    if arg_strs:
        return f"(call {callee} " + " ".join(arg_strs) + ")"
    else:
        return f"(call {callee})"


def is_first_base_ancestor(derived_name: str,
                           base_name: str,
                           ctx: CodegenContext) -> bool:
    if derived_name == base_name:
        return True

    visited: Set[str] = set()
    cur = derived_name

    while cur not in visited:
        visited.add(cur)
        t = ctx.type_env.get(cur)
        if not isinstance(t, ClassType) or not t.bases:
            break
        first = t.bases[0]
        if first == base_name:
            return True
        cur = first

    return False


def emit_assign(stmt: Assign,
                env: Dict[str, TypeNode],
                self_fields: Optional[Dict[str, TypeNode]],
                ctx: CodegenContext,
                indent: str) -> str:
    lhs = stmt.lhs

    if isinstance(stmt.lhs, LhsDeref) and isinstance(stmt.lhs.base, AIdent) \
            and isinstance(stmt.rhs, APrimary) and isinstance(stmt.rhs, AIdent):
        w_name = stmt.lhs.base.name
        r_name = stmt.rhs.name
        w_t = lookup_var_type(w_name, env, self_fields, ctx)
        r_t = lookup_var_type(r_name, env, self_fields, ctx)
        if w_t is not None and r_t is not None:
            w_res = resolve_alias(w_t, ctx)
            r_res = resolve_alias(r_t, ctx)
            if isinstance(w_res, WeakRefType) and isinstance(r_res, ManagedPtrType) \
                    and same_dyn_base(w_res.base, r_res.base, ctx):
                return f"{indent}(gc-weak-ref-write (L {w_name}) (L {r_name}))"

    if isinstance(stmt.lhs, LhsIdent) and isinstance(stmt.rhs, AUnary) \
            and stmt.rhs.op == "*" and isinstance(stmt.rhs.expr, AIdent):
        r_name = stmt.lhs.name
        w_name = stmt.rhs.expr.name
        r_t = lookup_var_type(r_name, env, self_fields, ctx)
        w_t = lookup_var_type(w_name, env, self_fields, ctx)
        if r_t is not None and w_t is not None:
            r_res = resolve_alias(r_t, ctx)
            w_res = resolve_alias(w_t, ctx)
            if isinstance(w_res, WeakRefType) and isinstance(r_res, ManagedPtrType) \
                    and same_dyn_base(w_res.base, r_res.base, ctx):
                return f"{indent}(gc-weak-ref-read {r_name} (L {w_name}))"

    lhs_type: Optional[TypeNode] = None
    lhs_code: str

    if isinstance(lhs, LhsIdent):
        lhs_code = lhs.name
        lhs_type = lookup_var_type(lhs.name, env, self_fields, ctx)

    elif isinstance(lhs, LhsField):
        addr = emit_lvalue_addr(AField(lhs.base, lhs.field), env, self_fields, ctx)
        lhs_code = addr
        if isinstance(lhs.base, AIdent):
            bt = lookup_var_type(lhs.base.name, env, self_fields, ctx)
            if bt is not None:
                flds = structlike_fields_of_type(bt, ctx)
                if flds and lhs.field in flds:
                    lhs_type = flds[lhs.field]

    elif isinstance(lhs, LhsIndex):
        addr = emit_lvalue_addr(AIndex(lhs.base, lhs.index), env, self_fields, ctx)
        lhs_code = addr
        base_t = get_aprimary_type(lhs.base, env, self_fields, ctx)
        if base_t is not None:
            t0 = resolve_alias(base_t, ctx)
            if isinstance(t0, ArrayType):
                lhs_type = t0.base
            elif isinstance(t0, SliceType):
                lhs_type = t0.base
            elif isinstance(t0, (PtrType, ManagedPtrType)):
                b = resolve_alias(t0.base, ctx)
                if isinstance(b, (ArrayType, SliceType)):
                    lhs_type = b.base

    elif isinstance(lhs, LhsDeref):
        base = lhs.base
        lhs_code = f"(* {emit_primary(base, env, self_fields, ctx)})"

    else:
        raise RuntimeError("unknown LHS kind")

    is_managed = lhs_type is not None and is_managed_type(lhs_type, ctx)
    if is_managed:
        op = "\":-\""
        rhs_code = emit_aexpr(stmt.rhs, env, self_fields, ctx)
    else:
        op = "\"=\""
        rhs = stmt.rhs
        rhs_code = emit_aexpr(rhs, env, self_fields, ctx)
        if isinstance(lhs, LhsIdent) and isinstance(rhs, AIdent) and lhs_type is not None:
            lhs_cls = class_name_of_pointer(lhs_type, ctx)
            rhs_t = lookup_var_type(rhs.name, env, self_fields, ctx)
            rhs_cls = class_name_of_pointer(rhs_t, ctx) if rhs_t is not None else None
            if lhs_cls and rhs_cls and lhs_cls != rhs_cls and is_subclass(rhs_cls, lhs_cls, ctx):
                if not is_first_base_ancestor(rhs_cls, lhs_cls, ctx):
                    rhs_code = f"(upcast (L {rhs.name}) from {rhs_cls} to {lhs_cls})"

    return f"{indent}({lhs_code} {op} {rhs_code})"


def emit_stmt_lines(stmt: Stmt,
                    env: Dict[str, TypeNode],
                    self_fields: Optional[Dict[str, TypeNode]],
                    ctx: CodegenContext,
                    indent: str,
                    ret_type: Optional[TypeNode]) -> List[str]:
    lines: List[str] = []

    is_ret_managed = ret_type is not None and is_managed_type(ret_type, ctx)

    if isinstance(stmt, Assign):
        lines.append(emit_assign(stmt, env, self_fields, ctx, indent))

    elif isinstance(stmt, MultiAssign):
        for lhs, rhs in zip(stmt.lhs_list, stmt.rhs_list):
            lines.append(emit_assign(Assign(lhs, rhs), env, self_fields, ctx, indent))

    elif isinstance(stmt, ExprStmt):
        call_code = emit_call_expr(stmt.call, env, self_fields, ctx)
        lines.append(f"{indent}{call_code}")

    elif isinstance(stmt, ReturnStmt):
        expr_code = emit_aexpr(stmt.expr, env, self_fields, ctx)
        if is_ret_managed:
            lines.append(f"{indent}(ref-return {expr_code})")
        else:
            lines.append(f"{indent}(return {expr_code})")

    elif isinstance(stmt, WhileStmt):
        cond = emit_bexpr(stmt.cond, env, self_fields, ctx)
        lines.append(f"{indent}(while {cond}")
        for s in stmt.body.stmts:
            lines.extend(emit_stmt_lines(s, env, self_fields, ctx, indent + "  ", ret_type))
        lines.append(f"{indent})")

    elif isinstance(stmt, IfStmt):
        cond = emit_bexpr(stmt.cond, env, self_fields, ctx)
        lines.append(f"{indent}(if {cond}")
        for s in stmt.then.stmts:
            lines.extend(emit_stmt_lines(s, env, self_fields, ctx, indent + "  ", ret_type))
        if stmt.els:
            lines.append(f"{indent} else")
            for s in stmt.els.stmts:
                lines.extend(emit_stmt_lines(s, env, self_fields, ctx, indent + "  ", ret_type))
        if lines:
            lines[-1] = lines[-1] + ")"

    elif isinstance(stmt, Block):
        for s in stmt.stmts:
            lines.extend(emit_stmt_lines(s, env, self_fields, ctx, indent, ret_type))

    return lines


def emit_func_decl(fn: FuncDecl, ctx: CodegenContext) -> str:
    env = build_func_env(fn.params, fn.body.locals, ctx)
    params = " ".join(name for name, _ in fn.params)
    if params:
        header = f"(function {fn.name} ({params})"
    else:
        header = f"(function {fn.name} ()"

    lines: List[str] = [header]
    indent = "  "

    var_line, init_stmts = emit_locals_and_inits(fn.body.locals, ctx)
    if var_line:
        lines.append(indent + var_line)
    for s in init_stmts:
        lines.append(indent + s)

    for st in fn.body.stmts:
        lines.extend(emit_stmt_lines(st, env, None, ctx, indent, fn.ret_type))

    lines.append(")")
    return "\n".join(lines)


def generate_llipl(p: Program) -> str:
    ctx = build_codegen_context(p)
    chunks: List[str] = []

    for d in p.decls:
        if isinstance(d, ConstDecl):
            chunks.append(emit_const_decl(d))
        elif isinstance(d, TypeDecl):
            code = emit_type_decl(d, ctx)
            if code:
                chunks.append(code)
        elif isinstance(d, VarDecl):
            chunks.append(emit_global_var(d, ctx))
        elif isinstance(d, FuncDecl):
            chunks.append(emit_func_decl(d, ctx))

    return "\n\n".join(chunks)


def run_debug(source: str) -> None:
    toks = Lexer(source).tokenize()

    try:
        prog = Parser(toks).parse_program()
        try:
            warnings = check_program_semantics(prog)
            if warnings:
                print("\n[WARNINGS]")
                for w in warnings:
                    print("!", w)
            print("\n✓ Parsed + Checked OK")
            print(generate_llipl(prog))
        except SemError as se:
            print(f"\n✗ Semantic error: {se}")
    except ParseError as e:
        print("✗ Parse error:", e)
    print()


if __name__ == "__main__":
    examples = {
        # 1..7 — базовые
        "1_minimal": """package main
const Ten = 10
var x int = 0

func main() int {
  return Ten
}
""",
        "2_calls": """package main
func square(x int) int { return x * x }
func use() int {
  callOnly()
  return square(3)
}
""",
        "3_if_else": """package main
func max2(a int, b int) int {
  if (a < b) {
    return b
  } else {
    return a
  }
}
""",
        "4_while_logic": """package main
func loop(n int) int {
  var i int = 0
  while (i < n && !(n == 0)) {
    i = i + 1
  }
  return i
}
""",
        "5_array": """package main
const N = 5
var xs [N]int

func put(i int, v int) {
  xs[i] = v
}
func get(i int) int {
  return xs[i]
}
""",
        "6_struct_go_style": """package main
type Point struct { x int; y int }
var p Point

func move(dx int, dy int) {
  p.x = p.x + dx
  p.y = p.y + dy
}
""",
        "7_struct_eq_style": """package main
type Point = struct { x int; y int }
var p Point

func move(dx int, dy int) {
  p.x = p.x + dx
  p.y = p.y + dy
}
""",

        # 8 — парсер ловит смешивание логики в AExpr (bool-операторы в return)
        "8_error_mix_bool_arith": """package main
func calc(a int, b int, c int, d int) int {
  return a + b * c < d && true
}
""",

        # 9 — class с методом, короткая форма полей
        "9_class_oop": """package main
type Point class {
  x int;
  y int;

  func (self *Point) move(dx int, dy int) {
    self.x = self.x + dx
    self.y = self.y + dy
  }
}
""",

        # 10 — dynvar и управляемая ссылка @ плюс nil
        "10_dynvar": """package main
type Node dynvar {
  next @Node;
  value int;
}

var root @Node

func initRoot() int {
  root = nil
  return 0
}
""",

        # 11 — срез в параметрах и nil как аргумент
        "11_slice_sum": """package main
func sum(xs []int, n int) int {
  var i int;
  var acc int;
  i = 0
  acc = 0
  while (i < n) {
    acc = acc + xs[i]
    i = i + 1
  }
  return acc
}

func main() int {
  var a[10] int
  return sum(a, 10)
}
""",

        # 12 — синтаксическая ошибка: локальная var внутри блока if
        "12_bad_local_in_block": """package main
func f() int {
  if (true) {
    var x int = 0
    return x
  }
}
""",

        # 13 — синтаксическая ошибка: метод внутри struct
        "13_bad_struct_method": """package main
type Bad struct {
  x int;
  func m() int { return x }
}
""",

        # 14 — семантическая: @ к не-dynvar (глобальная переменная)
        "14_bad_managed_non_dyn": """package main
var p @int
func f() int { return 0 }
""",

        # 15 — семантическая: адресная инициализация не-указателя
        "15_bad_addr_init_nonptr": """package main
func foo() int { return 0 }
var vt int = &foo
""",

        # 16 — семантическая: хорошая таблица адресов (массив указателей на функцию)
        "16_good_vtable_array_ptrs": """package main
func f1() int { return 1 }
func f2() int { return 2 }
const M = 2
var vt [M]*func() int = { &f1, &f2 }
""",

        # 17 — семантическая: неизвестная функция в вызове
        "17_bad_call_unknown": """package main
func g() int { return 0 }
func h() int { return unknown(1) }
""",

        # 18 — семантическая: неверная арность
        "18_bad_call_arity": """package main
func foo(a int, b int) int { return a }
func k() int { return foo(1) }
""",

        # 19 — семантическая: неизвестное поле
        "19_bad_field_unknown": """package main
type P struct { x int; y int }
var p P
func m() int { p.z = 1; return 0 }
""",

        # 20 — семантическая: доступ к полю у не-структуры
        "20_bad_field_on_non_agg": """package main
var i int
func m() int { i.x = 1; return 0 }
""",

        # 21. Ошибка: поле @int в struct
        "21_bad_field_managed_non_dyn": """package main
type S struct {
    p @int;
}
""",

        # 22. Ошибка: @Node в struct (управляемые поля только в dynvar)
        "22_bad_struct_managed_dyn": """package main
type Node dynvar {
    next @Node;
}
type Box struct {
    head @Node;
}
""",

        # 23. Ок: глобальный одиночный указатель на функцию инициализирован адресом функции
        "23_good_global_ptr_addr": """package main
func foo() int { return 0 }
var pf func() int = &foo

func main() int {
  return pf()
}
""",

        # 24. OK: неявное char -> int в присваивании и return
        "24_ok_implicit_char_to_int": """package main
func f(a char) int {
  var x int;
  x = a
  return a
}
""",

        # 25. Ошибка: int -> char без явного каста
        "25_bad_int_to_char_without_cast": """package main
func f(a int) int {
  var c char;
  c = a
  return 0
}
""",

        # 26. OK: явные приведения int -> char и char -> int
        "26_ok_int_to_char_with_cast": """package main
func f(a int) int {
  var c char;
  c = char(a)
  return int(c)
}
""",

        # 27. Ошибка: аргументу char передан int (нужен каст)
        "27_bad_call_arg_needs_cast": """package main
func putc(ch char) int { return 0 }
func main() int {
  return putc(65)
}
""",

        # 28. OK: аргументу char передан int с явным кастом
        "28_ok_call_arg_with_cast": """package main
func putc(ch char) int { return 0 }
func main() int {
  return putc(char(65))
}
""",

        # 29. Ошибка: разыменование не-указателя
        "29_bad_deref_nonptr": """package main
func f() int {
  var x int;
  return *x
}
""",

        # 30. Ошибка: & применяется не к value (адрес суммы)
        "30_bad_addr_of_rvalue": """package main
func f() int {
  var x int;
  var y int;
  var p *int;
  p = &(x + y)
  return 0
}
""",

        # 31. OK: индекс — char; тип элемента — int
        "31_ok_index_char": """package main
func f(xs []int, i char) int {
  return xs[i]
}
""",

        # 32. Ошибка: индекс не целочисленный
        "32_bad_index_nonint": """package main
type P struct { x int }
var ps [10]P
func f() int {
  return ps[*(0)]
}
""",

        # 33. OK: явный каст в return к char
        "33_ok_return_cast_char": """package main
func f(a int) char {
  return char(a)
}
""",

        # 34. OK: nil к управляемой ссылке @Node
        "34_ok_nil_managed": """package main
type Node dynvar {
  next @Node;
}
var head @Node

func clear() int {
  head = nil
  return 0
}
""",

        # 35. OK: nil к указателю на функцию
        "35_ok_nil_func_ptr": """package main
func f() int { return 1 }

var current *func() int

func reset() int {
  current = &f
  current = nil
  return 0
}
""",

        # 36. Наследование классов, корректное переопределение метода
        "36_class_inheritance_ok": """package main
type Base class {
  x int;
  func print(self *Base, mode int) int {
    return 0
  }
}

type Derived class (Base) {
  y int;
  func print(self *Derived, mode int) int {
    return 0
  }
}
""",

        # 37. Наследование: нисходящее приведение ok
        "37_downcast_ok": """package main
type Base class {
  x int;
}

type Derived class (Base) {
  y int;
}

func f(p *Base) int {
  var q *Derived;
  q = p.(Derived)
  return 0
}
""",

        # 38. Плохое нисходящее приведение (непотомок)
        "38_downcast_bad": """package main
type A class {
  x int;
}
type B class {
  y int;
}

func f(p *A) int {
  var q *B;
  q = p.(B)
  return 0
}
""",

        # 39. Конфликт имён полей между struct и class
        "39_bad_duplicate_field_names": """package main
type S struct {
  x int;
}
type C class {
  x int;
}
""",

        # 40. Конфликт методов в несвязанных классах
        "40_bad_method_conflict": """package main
type A class {
  func m(self *A) int { return 0 }
}
type B class {
  func m(self *B) int { return 0 }
}
""",
        # 41 — OK: init(*Class) и alloc(*@DynVar)
        "41_init_alloc_ok": """package main
    type C class {
      x int;
    }

    type D dynvar {
      next @D;
    }

    func f() int {
      var c C
      var d @D
      init(&c)
      alloc(&d)
      return 0
    }
    """,

        # 42 — ошибка: init не по классу, alloc не по *@DynVar
        "42_bad_init_alloc_args": """package main
    type C class { x int; }
    type D dynvar { next @D; }

    func badInit() int {
      var x int
      init(&x)
      return 0
    }

    func badAlloc() int {
      var x @D
      alloc(x)
      return 0
    }
    """,

        # 43 — unsafe / safe: warning только на unsafe
        "43_unsafe_vs_safe": """package main
    type Point dynvar {
      x int;
    }

    func create() @Point {
      return nil
    }

    func printPoint(p @Point, mode int) int {
      return mode
    }

    func getMode() int {
      return 0
    }

    func unsafe() int {
      printPoint(create(), getMode())
      return 0
    }

    func safe() int {
      var p @Point
      p = create()
      printPoint(p, getMode())
      return 0
    }
    """,

        # 44 — предупреждение по идентификаторам с "__"
        "44_reserved_identifiers": """package main
    var v__impl int

    func __helper() int {
      return 0
    }

    func main() int {
      return __helper()
    }
    """,
        "45_upcast": """package main
type A class { }
type B class { }
type C class (A, B) { }

func g(p *C) int {
  var q *B
  var r *A
  q = p
  r = p
  return 0
}
""",
        "46": """package main
type Stats struct {
    sum   int
    min   int
    max   int
    count int
}

func initStats(s *Stats) {
    s.sum = 0
    s.min = 0
    s.max = 0
    s.count = 0
}

func addValue(s *Stats, value int) {
    if s.count == 0 {
        s.min = value
        s.max = value
    }
    if value < s.min {
        s.min = value
    }
    if value > s.max {
        s.max = value
    }
    s.sum = s.sum + value
    s.count = s.count + 1
}

func addAbsValue(s *Stats, value int) {
    if value < 0 {
        value = -value
    }
    addValue(s, value)
}

func apply(xs [10]int, n int, s *Stats, useAbs int) {
    var i int = 0
    for i < n {
        if useAbs == 0 {
            addValue(s, xs[i])
        } else {
            addAbsValue(s, xs[i])
        }
        i = i + 1
    }
}

func bubbleSort(xs [10]int, n int) {
    var i int = 0
    var j int = 0
    var tmp int = 0

    for i < n {
        j = 0
        for j+1 < n {
            if xs[j] > xs[j+1] {
                tmp = xs[j]
                xs[j] = xs[j+1]
                xs[j+1] = tmp
            }
            j = j + 1
        }
        i = i + 1
    }
}

func main() int {
    var xs [10]int
    var n int
    var s Stats
    var useAbs int
    var avg int

    xs[0] = 5
    xs[1] = -3
    xs[2] = 8
    xs[3] = 0
    xs[4] = 4
    xs[5] = -1
    xs[6] = 7
    xs[7] = 2
    xs[8] = 9
    xs[9] = -6

    n = 10

    initStats(&s)

    useAbs = 0

    apply(xs, n, &s, useAbs)

    bubbleSort(xs, n)

    avg = s.sum / s.count
    return avg
}

""",
        "47_error_assign_struct": """
        package main

        type S struct {
            x int
            y int
        }

        func main() int {
            var a S
            var b S
            a = b // Ошибка: присваивание значения размером больше 1
            return 0
        }
        """,
        "48_ok_dynamic_arrays": """
        package main

        type D dynvar {
            x int
        }

        type S struct {
            y int
            z int
        }

        func main() int {
            var av @[]int // (var (refs av as ar))
            var as @[]S
            var ar @[]@D

            alloc(&av, 10) // (gc-alloc-val-array av 10)
            alloc(&as, 10) // (gc-alloc-val-array as (10 "*" S))
            alloc(&ar, 10) // (gc-alloc-ref-array ar 10)

            av[1] = av[2] // (((L av) "@" 1) "=" (L ((L av) "@" 2)))
            ar[1] = ar[2] // (((L ar) "@" 1) ":-" (L ((L ar) "@" 2)))
            as[3].y = as[3].z // ((((L as) "@" 3) "+" y) "=" (L (((L as) "@" 3) "+" z)))
            return 0
        }
        """,
        "49_weak_refs": """
        package main

        type D dynvar {
            x int
        }

        type Tree dynvar { // (dynvar Tree (refs parent left right))
            parent @weak Tree
            left @Tree
            right @Tree
        }

        func main() {
            var r @D // (var (refs r w))
            var w @weak D

            alloc(&r) // (gc-alloc r D)
            alloc(&w) // (gc-alloc-weak-ref w) // w - переменная, на стеке которая содержит адрес слабой ссылки
            weak_ref_write(w, r) // (gc-weak-ref-write (L w) (L r)) // поэтому чтобы получить саму слабую ссылку нужно её разыменовывать // вместо *w = r
            weak_ref_read(&r, w) // (gc-weak-ref-read r (L w)) // r = *w // r = weak_ref_read(w)
            /* Единственное, что можно делать со слабыми ссылками - класть туда сильную ссылку
            или извлекать адрес динамической переменной, присваивая сильной ссылке - написать проверки */
            /* refs в Tree должны быть  (var (refs r w))*/
        }
        """,
        '50_finalizers': """
        package main

        type D dynvar {
            field int
        }

        function cleanup(p @D) {
            p.field = 0 // (((L p) "+" field) "=" 0)
        }

        func main() {
            var p @D
            alloc(&p) // (gc-alloc p D)
            add_finalizer(p, cleanup) // (gc-add-finalizer (L p) cleanup)
            // тип add_finalizer(@D, func(@D)), т.е. ожидает динамическую переменную и функцию с одним аргументом
            // того же типа и без возвращаемого значения
        }
        """,
        '51': """
        func main() int {
            var a [3]int
            var b [3]int
        
            b[0], b[1], b[2] = 1, 2, 3
            return 0
        }
        """,

    }

    for name, src in examples.items():
        print("=" * 80)
        print(f"EXAMPLE: {name}")
        print("-" * 80)
        run_debug(src)
