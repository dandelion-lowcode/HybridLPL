grammar MerlinEx_ECommerce_txt_m_Description
Category_m_Description returns Category: 'category_m_Description' name=ID '{' 'description' description=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
