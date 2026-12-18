grammar MerlinEx_ECommerce_txt_m_Image2D_m_c1_or_m_Image2D_m_c2
Product_m_Image2D returns Product: 'product_m_Image2D' name=ID '{' 'price' price=NUMBER ('image2d' image2d+=[Image2D:ID] (',' image2d+=[Image2D:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
