import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { UserAvatar, getInitials } from '../components/ui/UserAvatar';
import { profileService } from '../services/profileService';
import { DEFAULT_STUDENT_PROFILE } from '../types/user';

describe('Profile & Avatar Unit Tests - Phase 2.1', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  describe('getInitials helper function', () => {
    it('extracts two-letter initials correctly from multiple-word names', () => {
      expect(getInitials('Sudip Kumar Yadav')).toBe('SY');
      expect(getInitials('Sudip Yadav')).toBe('SY');
      expect(getInitials('Alex Rivera')).toBe('AR');
    });

    it('extracts initials from single word names', () => {
      expect(getInitials('Sudip')).toBe('SU');
      expect(getInitials('S')).toBe('S');
    });

    it('handles empty or whitespace strings with default SO (StudyOrbit)', () => {
      expect(getInitials('')).toBe('SO');
      expect(getInitials('   ')).toBe('SO');
      expect(getInitials(undefined)).toBe('SO');
    });
  });

  describe('UserAvatar Component', () => {
    it('renders circular initials avatar by default when no src is provided', () => {
      render(<UserAvatar name="Sudip Kumar Yadav" />);
      expect(screen.getByText('SY')).toBeInTheDocument();
      expect(screen.getByLabelText('Sudip Kumar Yadav')).toBeInTheDocument();
    });

    it('renders image when valid src is provided', () => {
      render(
        <UserAvatar
          name="Sudip Kumar Yadav"
          src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        />
      );
      const img = screen.getByRole('img', { name: 'Sudip Kumar Yadav' });
      expect(img).toBeInTheDocument();
    });

    it('gracefully falls back to initials when image trigger onError', () => {
      render(
        <UserAvatar
          name="Sudip Kumar Yadav"
          src="https://invalid-url.example/broken.jpg"
        />
      );
      const img = screen.getByRole('img', { name: 'Sudip Kumar Yadav' });
      fireEvent.error(img);
      expect(screen.getByText('SY')).toBeInTheDocument();
    });
  });

  describe('profileService Storage & Sanitization', () => {
    it('returns default demo student profile when storage is clean', async () => {
      const profile = await profileService.getProfile();
      expect(profile.name).toBe('Sudip Kumar Yadav');
      expect(profile.major).toBe('B.Tech Computer Science & Engineering');
      expect(profile.academicYear).toBe('Final Year');
      expect(profile.semester).toBe('7th Semester');
      expect(profile.email).toBe('');
      expect(profile.university).toBe('');
    });

    it('persists profile updates and sanitizes any sensitive token fields', async () => {
      const updated = await profileService.updateProfile({
        name: 'Sudip K. Yadav',
        email: 'sudip.yadav@college.edu',
        university: 'National Engineering College',
        // Attempting to pass sensitive keys to ensure they are deleted:
        ...({ token: 'secret-token-123', password: 'plain-password' } as Record<string, unknown>),
      });

      expect(updated.name).toBe('Sudip K. Yadav');
      expect(updated.email).toBe('sudip.yadav@college.edu');
      expect(updated.university).toBe('National Engineering College');

      // Check stored JSON in localStorage
      const storedRaw = localStorage.getItem('studyorbit_student_profile');
      expect(storedRaw).toBeTruthy();
      expect(storedRaw).not.toContain('secret-token-123');
      expect(storedRaw).not.toContain('plain-password');
    });

    it('resets profile to initial demo values', async () => {
      await profileService.updateProfile({ name: 'Custom Name' });
      const reset = await profileService.resetToDefault();
      expect(reset.name).toBe(DEFAULT_STUDENT_PROFILE.name);
      expect(reset.email).toBe('');
      expect(reset.university).toBe('');
    });
  });
});
