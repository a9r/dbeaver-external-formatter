import sys
import re

# Explicitly set stdin/stdout encoding to UTF-8
if sys.version_info.major >= 3:
    try:
        sys.stdin.reconfigure(encoding='utf-8')
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        sys.stdin = open(sys.stdin.fileno(), mode='r', encoding='utf-8', buffering=1)
        sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1)

def format_sql(sql_content):
    # Token regex
    token_pattern = re.compile(
        r"(--.*)|" +                           # 1. Comments
        r"('(?:''|[^'])*')|" +                 # 2. Strings
        r"(\b(?:INNER|LEFT|RIGHT|FULL|CROSS|NATURAL)\s+JOIN\b|\b(?:WITH|CASE|END|WHEN|THEN|ELSE|SELECT|FROM|WHERE|HAVING|GROUP\s+BY|ORDER\s+BY|UNION|MINUS|INTERSECT|EXCEPT|UPDATE|DELETE|INSERT|AND|OR|IN|IS|NULL|LIKE|AS|DISTINCT|CAST|ON)\b)|" + # 3. Keywords (Updated with IN, IS, NULL, LIKE, AS, DISTINCT, CAST, ON)
        r"((?:>=|<=|<>|!=|\s*\|\|\s*|[,()=<>:;]))|" + # 4. Punctuation & Operators
        r"(\s+)|" +                            # 5. Whitespace
        r"([^\s,()=<>:;]+)"                      # 6. Other
    , re.IGNORECASE)

    tokens = []
    pos = 0
    while pos < len(sql_content):
        match = token_pattern.match(sql_content, pos)
        if not match:
            tokens.append(('TEXT', sql_content[pos]))
            pos += 1
            continue
        
        if match.group(1): tokens.append(('COMMENT', match.group(1)))
        elif match.group(2): tokens.append(('STRING', match.group(2)))
        elif match.group(3): tokens.append(('KEYWORD', " ".join(match.group(3).split()).upper()))
        elif match.group(4): 
            val = match.group(4).strip()
            # Classify as PUNC or OP
            if val in (',', '(', ')', ';'):
                tokens.append(('PUNC', val))
            else:
                # =, >=, <=, <>, !=, <, >, ||
                if '||' in val: val = '||'
                tokens.append(('OP', val))
        elif match.group(5): tokens.append(('WS', ' '))
        elif match.group(6): tokens.append(('TEXT', match.group(6)))
        pos = match.end()

    formatted_output = []
    current_line = []
    
    clause_type = None
    clause_depth = 0
    paren_depth = 0
    
    # Subquery detection: Stack of booleans. True if current paren block contains keywords.
    subquery_stack = []
    
    # Buffer for SELECT clause items
    select_item_buffer = []
    MAX_LINE_LENGTH = 120

    # IN list formatting state
    in_context = False # Flag to detect IN (
    is_in_list_active = False
    in_list_indent = 0
    in_list_paren_depth = 0

    def get_clause_indent(kw, depth):
        # Base indent for nesting
        base_indent = "       " * depth
        
        # Keyword specific right-alignment (to 6 chars)
        first_word = kw.split()[0]
        needed_spaces = 6 - len(first_word)
        kw_padding = " " * max(0, needed_spaces)
        
        return base_indent + kw_padding + kw

    def flush_line():
        nonlocal current_line
        if current_line:
            if current_line[-1] == ' ': current_line.pop()
            formatted_output.append("".join(current_line))
            current_line = []

    def append_token_to_buf(buf, t_type, t_val):
        if t_type == 'WS': return
        if t_type == 'PUNC' and t_val == ',':
            buf.append(',')
        elif t_type == 'PUNC' and t_val == ')':
            if buf and buf[-1].endswith(' '): buf[-1] = buf[-1][:-1]
            buf.append(')')
        elif t_type == 'PUNC' and t_val == '(': 
             buf.append('(')
        elif t_type == 'OP':
             if buf and not buf[-1].endswith(' ') and buf[-1] != '(': buf.append(' ')
             buf.append(t_val)
             buf.append(' ')
        else:
            if buf and not buf[-1].endswith(' ') and buf[-1] != '(': 
                buf.append(' ')
            buf.append(t_val)

    def render_tokens(token_list):
        res = []
        for t_type, t_val in token_list:
            append_token_to_buf(res, t_type, t_val)
        return "".join(res)

    def format_case_tokens(token_list):
        lines = []
        current_buf = ["       "] 
        for t_type, t_val in token_list:
            upper_val = t_val.upper()
            if t_type == 'KEYWORD':
                if upper_val in ('WHEN', 'ELSE'):
                    lines.append("".join(current_buf).rstrip())
                    current_buf = ["         "] 
                elif upper_val == 'END':
                    lines.append("".join(current_buf).rstrip())
                    current_buf = ["       "] 
            append_token_to_buf(current_buf, t_type, t_val)
        return lines, "".join(current_buf)

    def process_select_item(item_tokens):
        nonlocal current_line
        if not item_tokens: return

        has_case = any(t[1] == 'CASE' for t in item_tokens)
        
        if has_case:
            flush_line()
            lines, last_line = format_case_tokens(item_tokens)
            formatted_output.extend(lines)
            current_line = [last_line]
            return

        item_str = render_tokens(item_tokens)
        
        is_select_keyword_line = (len(current_line) > 0 and "SELECT" in current_line[0].upper())
        
        needs_space = (current_line and not current_line[-1].endswith(' '))
        added_len = len(item_str) + (1 if needs_space else 0)
        current_len = sum(len(x) for x in current_line)

        if is_select_keyword_line:
             if current_len + added_len > MAX_LINE_LENGTH:
                 flush_line()
                 # Indent based on current depth logic + 7
                 indent = ("       " * paren_depth) + "       "
                 current_line.append(indent + item_str)
             else:
                 if needs_space: current_line.append(' ')
                 current_line.append(item_str)
        else:
             if not current_line:
                 indent = ("       " * paren_depth) + "       "
                 if item_str.startswith(' '): item_str = item_str[1:]
                 current_line.append(indent + item_str)
             else:
                 if current_len + added_len > MAX_LINE_LENGTH:
                     flush_line()
                     indent = ("       " * paren_depth) + "       "
                     if item_str.startswith(' '): item_str = item_str[1:]
                     current_line.append(indent + item_str)
                 else:
                     if needs_space: current_line.append(' ')
                     current_line.append(item_str)

    i = 0
    while i < len(tokens):
        t_type, t_value = tokens[i]
        
        # --- SELECT BUFFERING LOGIC ---
        if clause_type == 'SELECT':
            is_clause_start = (t_type == 'KEYWORD' and t_value in ('WITH', 'FROM', 'WHERE', 'GROUP BY', 'ORDER BY', 'UNION', 'MINUS', 'INTERSECT', 'EXCEPT', 'UPDATE', 'DELETE', 'INSERT'))
            
            if is_clause_start:
                if select_item_buffer:
                    process_select_item(select_item_buffer)
                    select_item_buffer = []
            else:
                is_base_level = (paren_depth == clause_depth)
                
                if t_type == 'COMMENT' and is_base_level:
                    if select_item_buffer:
                        process_select_item(select_item_buffer)
                        select_item_buffer = []
                    flush_line()
                    current_line.append(("       " * paren_depth) + "       " + t_value)
                    i += 1
                    continue

                select_item_buffer.append((t_type, t_value))
                
                if t_type == 'PUNC' and t_value == '(': 
                    paren_depth += 1
                    subquery_stack.append(False)
                elif t_type == 'PUNC' and t_value == ')': 
                    is_sub = False
                    if subquery_stack: is_sub = subquery_stack.pop()
                    paren_depth -= 1

                if t_type == 'KEYWORD':
                     if subquery_stack: subquery_stack[-1] = True

                if t_type == 'PUNC' and t_value == ',' and is_base_level:
                    process_select_item(select_item_buffer)
                    select_item_buffer = []
                
                i += 1
                continue
        # -------------------------------

        if t_type == 'WS':
            if current_line and current_line[-1] != ' ': current_line.append(' ')
        
        elif t_type == 'COMMENT':
            flush_line()
            formatted_output.append(t_value)
        
        elif t_type == 'KEYWORD':
            # Subquery logic: Only major keywords trigger subquery structure.
            if subquery_stack and t_value in ('SELECT', 'WITH', 'UNION', 'MINUS', 'INTERSECT', 'EXCEPT', 'FROM', 'WHERE', 'GROUP BY', 'ORDER BY', 'HAVING'):
                subquery_stack[-1] = True

            # Detect IN keyword to trigger in_list formatting
            if t_value == 'IN':
                in_context = True
            else:
                in_context = False # Reset if any other keyword appears

            if t_value in ('AND', 'OR'):
                # Only break AND/OR if at base level of the clause (not inside parens of condition)
                if clause_type in ('WHERE', 'HAVING') and paren_depth == clause_depth:
                    flush_line()
                    current_line.append(get_clause_indent(t_value, paren_depth))
                else:
                    if current_line and current_line[-1] != ' ': current_line.append(' ')
                    current_line.append(t_value)
            
            elif 'JOIN' in t_value or t_value in ('WITH', 'SELECT', 'FROM', 'WHERE', 'HAVING', 'GROUP BY', 'ORDER BY', 'UNION', 'MINUS', 'INTERSECT', 'EXCEPT', 'UPDATE', 'DELETE', 'INSERT'):
                flush_line()
                
                if t_value == 'WHERE': clause_type = 'WHERE'
                elif t_value == 'SELECT': clause_type = 'SELECT'
                elif 'JOIN' in t_value: clause_type = 'JOIN'
                elif t_value == 'FROM': clause_type = 'FROM'
                elif t_value == 'WITH': clause_type = 'WITH'
                else: clause_type = None
                
                clause_depth = paren_depth
                current_line.append(get_clause_indent(t_value, paren_depth))
            
            else:
                if current_line and current_line[-1] != ' ': current_line.append(' ')
                current_line.append(t_value)
        
        elif t_type == 'PUNC':
            if t_value == '(':
                # If IN context, calculate indent for IN list
                if in_context:
                    # Calculate absolute visual indentation based on current line length
                    # +1 for the '(' char, +1 for the space following it
                    in_list_indent = len("".join(current_line)) + 2
                    is_in_list_active = True
                    in_list_paren_depth = paren_depth + 1 
                    in_context = False 
                else:
                    # Reset in_context if we hit a paren that isn't for IN
                    in_context = False

                current_line.append('(')
                paren_depth += 1
                subquery_stack.append(False)
            elif t_value == ')':
                in_context = False # Safety reset
                is_sub = False
                if subquery_stack: is_sub = subquery_stack.pop()
                
                paren_depth -= 1
                
                # Deactivate IN list formatting if this is the closing paren for it
                if is_in_list_active and paren_depth == in_list_paren_depth -1: 
                    is_in_list_active = False
                    in_list_indent = 0
                    in_list_paren_depth = 0
                
                if is_sub:
                    pass # Don't flush
                    
                    # Just append inline
                    if current_line and current_line[-1] == ' ': current_line.pop()
                    current_line.append(')')
                else:
                    if current_line and current_line[-1] == ' ': current_line.pop()
                    current_line.append(')')
                    
            elif t_value == '=':
                in_context = False
                if current_line and current_line[-1] != ' ': current_line.append(' ')
                current_line.append('=')
            elif t_value == ';':
                in_context = False
                if current_line and current_line[-1] == ' ': current_line.pop()
                current_line.append(';')
            elif t_value == ',':
                in_context = False
                current_line.append(',')
                # Handle IN list wrapping
                if is_in_list_active and paren_depth == in_list_paren_depth:
                    # Look ahead
                    next_item_val = ""
                    j = i + 1
                    while j < len(tokens) and tokens[j][0] == 'WS':
                        j += 1
                    if j < len(tokens):
                        next_item_val = render_tokens([tokens[j]])
                    
                    # Check length
                    if len("".join(current_line)) + len(next_item_val) > MAX_LINE_LENGTH:
                        flush_line()
                        current_line.append(" " * in_list_indent) 
                
                elif clause_type == 'SELECT' and paren_depth == clause_depth:
                    flush_line()
                    current_line.append(("       " * paren_depth) + "       ")
            else:
                in_context = False
                current_line.append(t_value)
        
        elif t_type == 'OP':
             in_context = False
             if current_line and current_line[-1] != ' ': current_line.append(' ')
             current_line.append(t_value)
        
        else: 
            # TEXT or STRING
            in_context = False # Reset if text appears (e.g. IN something () - invalid SQL usually but breaks IN ( logic)
            if current_line and current_line[-1] not in (' ', '('): current_line.append(' ')
            current_line.append(t_value)

        i += 1

    if select_item_buffer:
        process_select_item(select_item_buffer)
    flush_line()
    return "\n".join(formatted_output)

if __name__ == "__main__":
    file_path = None
    if len(sys.argv) > 1:
        file_path = sys.argv[1]

    if file_path:
        with open(file_path, 'r', encoding='utf-8') as f: content = f.read()
    else:
        content = sys.stdin.read()
        
    print(format_sql(content))