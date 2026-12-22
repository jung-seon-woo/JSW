// 색과 공통 부품. 색은 웹 화면(frontend/src/styles.css)과 같다.

import { Pressable, StyleSheet, Text, TextInput, useColorScheme } from 'react-native'

const light = {
  bg: '#f6f7f9', surface: '#ffffff', text: '#1d2330', muted: '#5f677a', line: '#e3e6ec',
  accent: '#2f6fed', accentSoft: '#e8efff', onAccent: '#ffffff', danger: '#c93a3a', dangerSoft: '#fdecec',
  pin: '#97610f', pinSoft: '#fdf4e3',
}
const dark = {
  bg: '#12151b', surface: '#1b1f27', text: '#e6e9ef', muted: '#98a0b3', line: '#2b313c',
  accent: '#6d9bff', accentSoft: '#1f2a44', onAccent: '#0d1526', danger: '#ff7b7b', dangerSoft: '#3a1f22',
  pin: '#f0b45a', pinSoft: '#33291a',
}

export const useColors = () => (useColorScheme() === 'dark' ? dark : light)

export function Txt({ muted, bold, size = 15, color, style, ...props }) {
  const c = useColors()
  return (
    <Text
      style={[{ color: color ?? (muted ? c.muted : c.text), fontSize: muted && size === 15 ? 13 : size, fontWeight: bold ? '700' : '400' }, style]}
      {...props}
    />
  )
}

export function Badge({ kind, children }) {
  const c = useColors()
  const [color, backgroundColor] = { pin: [c.pin, c.pinSoft], danger: [c.danger, c.dangerSoft] }[kind] ?? [c.accent, c.accentSoft]
  return <Text style={[styles.badge, { color, backgroundColor }]}>{children}</Text>
}

export function Button({ title, kind, on, style, disabled, ...props }) {
  const c = useColors()
  const primary = kind === 'primary'
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      style={({ pressed }) => [
        styles.button,
        { backgroundColor: primary ? c.accent : on ? c.accentSoft : c.surface, borderColor: primary || on ? c.accent : c.line },
        (pressed || disabled) && { opacity: 0.6 },
        style,
      ]}
      {...props}
    >
      <Text style={{ fontSize: 14, fontWeight: '500', color: primary ? c.onAccent : kind === 'danger' ? c.danger : on ? c.accent : c.text }}>{title}</Text>
    </Pressable>
  )
}

export function Input({ style, ...props }) {
  const c = useColors()
  return (
    <TextInput
      placeholderTextColor={c.muted}
      style={[styles.input, { color: c.text, backgroundColor: c.surface, borderColor: c.line }, style]}
      {...props}
    />
  )
}

export const styles = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' },
  badge: { fontSize: 12, fontWeight: '500', paddingHorizontal: 8, paddingVertical: 2, borderRadius: 99, overflow: 'hidden' },
  button: { minHeight: 44, paddingHorizontal: 14, borderRadius: 8, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  input: { minHeight: 46, borderWidth: 1, borderRadius: 8, paddingHorizontal: 12, paddingVertical: 10, fontSize: 15 },
  form: { padding: 16, gap: 12 },
})
