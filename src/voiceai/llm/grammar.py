def tool_json_grammar() -> str:
    # GBNF grammar for llama.cpp to restrict to our JSON schema
    return r'''
root            ::= object
object          ::= "{" ws pair (ws "," ws pair)* ws "}"
pair            ::= string ws ":" ws (string | array | object)

# Specific keys with limited values
tool_object     ::= "{" ws "\"tool\"" ws ":" ws tool_value ws "," ws "\"args\"" ws ":" ws args_object (ws "," ws say_pair)? ws "}"
root            ::= tool_object

tool_value      ::= "\"dictate\"" | "\"press_keys\"" | "\"run_command\"" | "\"none\""

args_object     ::= "{" ws (args_pairs)? ws "}"
args_pairs      ::= (text_pair | keys_pair | command_pair) (ws "," ws (text_pair | keys_pair | command_pair))*
text_pair       ::= "\"text\"" ws ":" ws string
keys_pair       ::= "\"keys\"" ws ":" ws array
command_pair    ::= "\"command\"" ws ":" ws string

say_pair        ::= "\"say\"" ws ":" ws string

array           ::= "[" ws (string (ws "," ws string)*)? ws "]"

string          ::= '"' chars '"'
chars           ::= char*
char            ::= unescaped | escape seq
unescaped       ::= [^\\"\u0000-\u001F]
escape          ::= "\\"
seq             ::= '"' | "\\" | "/" | "b" | "f" | "n" | "r" | "t" | unicode
unicode         ::= "u" hex hex hex hex
hex             ::= [0-9a-fA-F]
ws              ::= [ \t\n\r]*
'''
