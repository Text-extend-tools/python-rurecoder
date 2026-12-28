# -*- coding: utf-8 -*-

from __future__ import with_statement

from .pyver import *
import json
import re

__all__ = ['BaseRecoder']

if pyver == 2:
    _html_unescape = HTMLParser.HTMLParser().unescape
else:
    import html as _html
    _html_unescape = _html.unescape

class BaseRecoder(object):
    base_dir = None
    file_3grams = None
    file_plus_words = None
    codings = None

    funcs = [
        [lambda *args, **kwargs: kwargs['text'].encode(kwargs['coding'], errors=kwargs['errors']), True, (unicode_type,)],
        [lambda *args, **kwargs: kwargs['text'].decode(kwargs['coding'], errors=kwargs['errors']), True, (encoded_type,)],
        [lambda *args, **kwargs: unquote_plus(kwargs['text']), False, (encoded_type,)],
        [lambda *args, **kwargs: unquote_plus(kwargs['text'].replace('=', '%')), False, (encoded_type,)],
        [lambda *args, **kwargs: _html_unescape(kwargs['text']), False, (unicode_type,)],
    ]

    regular_error_classes = (
        UnicodeError,
        AttributeError,  # for py3 support
        TypeError,  # for py3 unquote_plus on bytes
    )

    def __init__(self, depth=2, errors='ignore', use_plus_words=False):
        self.depth = depth
        self.errors = errors
        self.use_plus_words = use_plus_words
        self.last_transform = None

        with open(self.file_3grams) as f:
            self.grams = json.load(f)

        with open(self.file_plus_words) as f:
            self.plus_words = set(json.load(f))

    def _contains_plus_word(self, text):
        for word in self.plus_words:
            if (' ' + word + ' ') in text:
                return True
        return False

    def _iter(self, text, depth, transform=lambda _text: _text):
        if depth <= 0:
            return
        for func, coding_dependent, allowed_types in self.funcs:
            if not isinstance(text, allowed_types): continue
            for coding in (self.codings if coding_dependent else ['fake_coding']):
                try:
                    fixed_text = func(text=text, coding=coding, errors=self.errors)
                    new_transform = lambda _text, _func=func, _transform=transform, _coding=coding: _func(text=_transform(_text), coding=_coding, errors=self.errors)
                    yield fixed_text, new_transform
                    for sub_fixed_text, sub_new_transform in self._iter(fixed_text, depth - 1, new_transform):
                        yield sub_fixed_text, sub_new_transform
                except self.regular_error_classes:
                    pass

    def _calc_weight(self, text):
        weight = 0.0
        count = 0

        for i in range_iterator(len(text) - 2):
            gram = text[i:i+3]
            weight += self.grams.get(gram, 0.0)
            count += 1
        return (weight / count) if count else 0.0

    def fix(self, unicode_text):
        max_weight = self._calc_weight(unicode_text.lower())
        max_text = unicode_text
        for fixed_text, transform in self._iter(unicode_text, self.depth):
            if not isinstance(fixed_text, unicode_type):
                continue
            fixed_text = fixed_text.lower()
            weight = self._calc_weight(fixed_text)
            if weight > max_weight and (not self.use_plus_words or self._contains_plus_word(fixed_text)):
                max_weight = weight
                max_text = transform(unicode_text)
                self.last_transform = transform
        return max_text

    def fix_mixed(self, unicode_text, separator_pattern=r'(\s+)'):
        """Decode text that may contain multiple segments garbled with different encodings.

        Splits the input by whitespace/delimiters, evaluates each non-whitespace
        chunk (and adjacent chunks that share the same encoding) independently,
        and reassembles the decoded string while preserving original separators.
        """
        parts = re.split(separator_pattern, unicode_text)
        decoded_parts = []
        for part in parts:
            if not part or re.fullmatch(separator_pattern, part):
                decoded_parts.append(part)
            else:
                decoded_parts.append(self.fix_common(part))
        return ''.join(decoded_parts)

    def fix_common(self, unicode_text):
        max_weight = self._calc_weight(unicode_text.lower())
        max_text = unicode_text

        for ce in self.codings:
            for cd in self.codings:
                if ce == cd: continue
                try:
                    fixed_text = unicode_text.encode(ce, errors=self.errors).decode(cd, errors=self.errors).lower()
                    weight = self._calc_weight(fixed_text)
                    if weight > max_weight and (not self.use_plus_words or self._contains_plus_word(fixed_text)):
                        max_weight = weight
                        max_text = unicode_text.encode(ce, errors=self.errors).decode(cd, errors=self.errors)
                        self.last_transform = lambda text, _ce=ce, _cd=cd: text.encode(_ce, errors=self.errors).decode(_cd, errors=self.errors)
                except self.regular_error_classes:
                    pass
        return max_text
