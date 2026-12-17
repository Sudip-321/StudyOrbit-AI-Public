import React, { useEffect, useState } from 'react';
import { cn } from '../../lib/utils';

interface UserAvatarProps {
  name?: string;
  src?: string | null;
  avatarUrl?: string | null;
  size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl';
  className?: string;
  showRoleBadge?: boolean;
  role?: 'student' | 'admin';
  showBorder?: boolean;
}

/**
 * Dynamically derives uppercase initials from user's full name.
 * e.g., "Sudip Kumar Yadav" -> "SY"
 *       "Sudip Yadav"       -> "SY"
 *       "Sudip"             -> "SU"
 *       ""                  -> "SO" (StudyOrbit)
 */
export function getInitials(name?: string): string {
  if (!name || !name.trim()) return 'SO';
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return 'SO';
  if (parts.length === 1) {
    const single = parts[0];
    return single.length >= 2 ? single.substring(0, 2).toUpperCase() : single.toUpperCase();
  }
  // First word initial + Last word initial
  const first = parts[0][0];
  const last = parts[parts.length - 1][0];
  return (first + last).toUpperCase();
}

const SIZE_MAP = {
  sm: {
    container: 'h-7 w-7 text-[10px]',
    badge: 'h-2 w-2 ring-1',
  },
  md: {
    container: 'h-9 w-9 text-xs',
    badge: 'h-2.5 w-2.5 ring-2',
  },
  lg: {
    container: 'h-12 w-12 text-sm',
    badge: 'h-3 w-3 ring-2',
  },
  xl: {
    container: 'h-16 w-16 text-base',
    badge: 'h-3.5 w-3.5 ring-2',
  },
  '2xl': {
    container: 'h-24 w-24 text-2xl',
    badge: 'h-4 w-4 ring-2',
  },
};

export const UserAvatar: React.FC<UserAvatarProps> = ({
  name = 'Sudip Kumar Yadav',
  src,
  avatarUrl,
  size = 'md',
  className,
  showRoleBadge = false,
  role = 'student',
  showBorder = false,
}) => {
  const [hasImageError, setHasImageError] = useState(false);
  const initials = getInitials(name);
  const sizeConfig = SIZE_MAP[size] || SIZE_MAP.md;
  const imageSource = src || avatarUrl;

  useEffect(() => {
    setHasImageError(false);
  }, [imageSource]);

  const hasValidPhoto = Boolean(imageSource && imageSource.trim() && !hasImageError);

  return (
    <div
      className={cn(
        'relative inline-flex shrink-0 select-none items-center justify-center',
        showBorder && 'rounded-full ring-2 ring-indigo-500/40 dark:ring-indigo-400/40',
        className
      )}
    >
      {hasValidPhoto ? (
        <img
          src={imageSource || ''}
          alt={name}
          onError={() => setHasImageError(true)}
          className={cn(
            'rounded-full object-cover ring-2 ring-indigo-500/30 dark:ring-indigo-400/30 shadow-sm transition-all',
            sizeConfig.container
          )}
        />
      ) : (
        <div
          aria-label={name}
          className={cn(
            'flex items-center justify-center rounded-full font-heading font-extrabold text-white tracking-wider',
            'bg-gradient-to-tr from-indigo-600 via-indigo-500 to-violet-600 shadow-md shadow-indigo-500/20',
            'ring-2 ring-indigo-500/30 dark:ring-indigo-400/20',
            sizeConfig.container
          )}
        >
          <span>{initials}</span>
        </div>
      )}

      {showRoleBadge && (
        <span
          className={cn(
            'absolute bottom-0 right-0 rounded-full ring-white dark:ring-[#0F172A]',
            role === 'admin' ? 'bg-violet-500' : 'bg-emerald-500',
            sizeConfig.badge
          )}
          title={`Role: ${role === 'admin' ? 'Administrator' : 'Student'}`}
        />
      )}
    </div>
  );
};
