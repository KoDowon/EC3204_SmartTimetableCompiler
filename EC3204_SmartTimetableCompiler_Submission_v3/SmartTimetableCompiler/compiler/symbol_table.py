from dataclasses import dataclass,field
from .diagnostics import CompilerError
from .type_system import SIGNATURES, Const

@dataclass
class CourseSymbol:
    id: int
    declaration: object
    sections: dict = field(default_factory=dict)

@dataclass
class SectionSymbol:
    id: int
    course_id: int
    declaration: object

class SymbolTable:
    def __init__(self):
        self.courses={}; self.constants={}; self.functions=SIGNATURES
        self.section_count=0
    def check_new(self,token):
        if token.text in self.courses or token.text in self.constants or token.text in self.functions:
            raise CompilerError('SEM005',f'duplicate or reserved name {token.text!r}',token.span)
    def declare_course(self,decl):
        self.check_new(decl.name)
        course=CourseSymbol(len(self.courses),decl)
        self.courses[decl.name.text]=course
        for s in decl.sections:
            if s.name.text in course.sections:
                raise CompilerError('SEM005',f'duplicate section {s.name.text!r}',s.name.span)
            course.sections[s.name.text]=SectionSymbol(self.section_count,course.id,s)
            self.section_count+=1
    def declare_constant(self,token,value:Const):
        self.check_new(token); self.constants[token.text]=value
    def lookup_course(self,token):
        if token.text not in self.courses:
            raise CompilerError('SEM001',f'unknown course {token.text!r}',token.span)
        return self.courses[token.text]
    def lookup_section(self,course_token,section_token):
        course=self.lookup_course(course_token)
        if section_token.text not in course.sections:
            raise CompilerError('SEM002',f'unknown section {section_token.text!r} in {course_token.text!r}',section_token.span)
        return course.sections[section_token.text]
